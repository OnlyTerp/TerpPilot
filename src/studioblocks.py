"""Finished, proven blocks for Roblox games. The model chooses blocks, sets them and links them; it writes no Luau here.
The Luau is ours, in src/blocks/, one file for each block with its settings and their limits at the top. What a block does is said
(`tell`) and checked (`checks`) by this file, never by the model. What no block can do goes to studiowish.py as new code.

All blocks talk in one way, so that any two fit:
  - an event Did in each block that can notice something, and Go in each that can be set off. The script Connections says which starts which.
  - what a player owns is a number on him, an attribute: Coins, Keys. Every script reads and writes the same one."""
import difflib
import functools
import json
import math
import re
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path

import pc
import studiowish as w

HERE = Path(__file__).with_name("blocks")
PALETTE = dict(red=(224, 52, 52), orange=(245, 136, 40), yellow=(250, 212, 60), gold=(255, 190, 48), brown=(128, 84, 50), green=(64, 186, 86), lime=(150, 226, 60), teal=(40, 176, 168), cyan=(66, 214, 230), turquoise=(60, 206, 196), blue=(58, 122, 236),
               purple=(146, 82, 222), violet=(150, 100, 238), pink=(250, 128, 190), magenta=(226, 60, 200), white=(246, 248, 252), black=(26, 28, 34), grey=(134, 138, 148), silver=(200, 206, 216), beige=(230, 212, 176), tan=(208, 174, 124))
# Files that come with Roblox, and how fast each is played. What a word may stand for was listened to, see out/RobloxBlocks.md
SOUNDS = dict(chime=("electronicpingshort.mp3", 1.5), beep=("electronicpingshort.mp3", 2.2), click=("switch.mp3", 2.2), boom=("impact_explosion_03.mp3", 1), roar=("ouch.ogg", .3), growl=("bass.mp3", .3), splash=("impact_water.mp3", 1.6), fanfare=("victory.mp3", 1),
              whoosh=("action_jump.mp3", 1.6), slash=("unsheath.mp3", 1), squish=("ice.mp3", 1), hit=("woodwood2.mp3", .5), boing=("splat.mp3", 1), horn=("electronicpingshort.mp3", .3), pop=("Kerplunk.mp3", 1), thud=("collide.mp3", 1), creak=("unsheath.mp3", .3))
LOOPS = dict(wind=("action_falling.ogg", .5), hum=("action_falling.ogg", .3), water=("action_swim.mp3", .5), music=("", 1))
COLOR = dict(door="brown", button="red", zone="green", pickup="gold", chest="brown", mover="blue", platforms="blue", bouncer="pink", hazard="orange", teleporter="purple", checkpoint="white", spawner="grey", boost="cyan", npc="blue", enemy="green",
             shop="red", machine="teal", leaderboard="gold", teams="red", sign="gold", effect="orange", prop="brown")
PROP = dict(cloud="white", tree="green", bush="green", flower="pink", rock="grey", crystal="purple", lamp="yellow", campfire="orange", house="beige", cave="grey", tower="beige", waterfall="cyan", pond="blue", fountain="cyan", statue="silver", flag="red", windmill="beige",
            butterfly="orange", ring="cyan", sofa="red", wall="grey", path="beige", mushroom="red", pillar="white", ramp="yellow", arch="beige", ladder="silver", scarecrow="red")
MOVES = {"prop", "sign", "pickup", "button"}                # what may move for the eyes. The others move on the server
SCALES = {"door", "button", "pickup", "chest", "bouncer", "teleporter", "checkpoint", "npc", "enemy", "shop", "machine", "leaderboard", "sign", "prop", "teams"}
COMMON = {
    "look": """color | color | {color} | its main colour
size | 0.4..5 | 1 | 1 is usual, 2 is twice as big
motion | none spin bob sway wobble pulse drift | none | it moves a little all the time
glow | yes no | no | it shines, a light in its colour
aura | none sparkles smoke steam fire embers bubbles leaves | none | something that rises from it all the time
label | text |  | words above it""",
    "react": """sound | none {sounds} | none | heard when it happens
burst | none sparkles confetti smoke dust splash fire | none | a puff of it when it happens
shake | yes no | no | the camera shakes when it happens
message | text |  | shown on the player's screen when it happens""",
    "gate": """needs | item |  | the number a player must have, like Coins or RedKeys. Empty = everybody
amount | 1..100000 | 1 | how much of it
takes | yes no | no | yes = it is taken from him, he pays. no = he only has to have it""",
    "reward": """gives | item |  | a number the player gets when it happens, like Coins
worth | 1..100000 | 1 | how much of it""",
}
TAKEN = set("""base post beam leaf edge leg step side mist prompt label line glow aura sound burst plate rim word handle bell rock vein soil plant trunk leaves top body fire chimney front tool pole roof ring water knob foot column window slot area floor tile
view middle bow bit lid band lock inside ribbon trim bar cap stem dot mat coil pool ray blade hub coals flames spike source trail swirl pad flag thing head guard flame arrow bank left speech mark title humanoid eye counter price tower hopper nose belt rail crusher
glowing drop board face rows back fill cloud spot seat bulb light log stone petal deck truss room wall lintel boulder core stair cliff ledge spray basin column bowl jet statue block legs arms chest cloth wheel sail pillar puff bug wing slab message black screen
player numbers connections motion profiles did go began saw dawn times workspace baseplate spawnlocation me sky camera events paper stand pin frame tip chassis hood shield tail""".split())


@dataclass(frozen=True)
class Setting:
    name: str
    kind: str
    default: object
    doc: str


@dataclass(frozen=True)
class Block:
    name: str
    what: str
    has: frozenset
    also: tuple
    settings: dict
    parts: dict                                 # build, server, client, server in tool


@dataclass(frozen=True)
class Use:
    """One block in one plan, with every setting filled in."""
    kind: str
    name: str
    set: dict
    quote: str = ""
    at: str = ""
    given: frozenset = frozenset()              # what the model set itself
    spot: tuple = (0, 0, 0)
    spots: tuple = ()
    exit: tuple = (0, 0, 0)
    turn: int = 0

    @property
    def block(self):
        return blocks()[self.kind]

    @property
    def home(self):
        """The name of what holds Did, Go and Times: the thing itself, or a folder for what is no thing."""
        return self.name if "look" in self.block.has else self.name + "Events"

    def __getitem__(self, key):
        return self.set.get(key)


@dataclass(frozen=True)
class Plan:
    text: str
    name: str
    uses: tuple = ()
    links: tuple = ()                           # (from, event, to, seconds)
    code: tuple = ()                            # (his words, what it has to do)
    cannot: tuple = ()
    left: tuple = ()                            # his words that nothing in it does
    game: bool = False
    key: str = field(default="", compare=False)

    def use(self, name):
        return next(u for u in self.uses if u.name == name)


# ---- the library --------------------------------------------------------------------------
@functools.cache
def pieces():
    text = (HERE / "common.luau").read_text("utf-8")
    return {m[1]: m[2].strip("\n") for m in re.finditer(r"(?ms)^=== (\w+)\n(.*?)(?=^=== |\Z)", text)}


def setting(line, **more):
    name, kind, default, doc = (x.strip() for x in line.format(**more).split("|", 3)) if more else (x.strip() for x in line.split("|", 3))
    s = Setting(name, kind, None, doc)
    if kind in ("goods", "entries"):
        return s
    return replace(s, default=read(s, default) if default or kind not in ("item", "text") else "")


@functools.cache
def blocks():
    found = {}
    for path in sorted(HERE.glob("*.luau")):
        if path.stem == "common":
            continue
        head, *_ = (text := path.read_text("utf-8")).split("===", 1)
        rows = [x[3:] for x in head.splitlines() if x.startswith("-- ")]
        name, what = (x.strip() for x in rows[0].split("|", 1))
        has, also, own = frozenset(), [], []
        for row in rows[1:]:
            if row.startswith("has |"):
                has = frozenset(row[5:].split())
            elif row.startswith("also |"):
                also.append(tuple(x.strip() for x in row[6:].split("|")))
            else:
                own.append(setting(row))
        for part in ("look", "react", "gate", "reward"):
            if part in has:
                for row in COMMON[part].splitlines():
                    s = setting(row, color=COLOR.get(name, "blue"), sounds=" ".join(SOUNDS)) if "{" in row else setting(row)
                    if s.name in [o.name for o in own] or s.name == "motion" and name not in MOVES or s.name == "size" and name not in SCALES or s.name == "burst" and "look" not in has and name not in ("tool", "ability"):
                        continue
                    own.append(s)
        if name == "pickup":                    # a coin that does not turn is a disc in the air
            own = [replace(s, default="spin") if s.name == "motion" else replace(s, default="Coins") if s.name == "gives" else s for s in own]
        parts = {m[1]: m[2].strip("\n") for m in re.finditer(r"(?ms)^=== (build|server in tool|server|client)\n(.*?)(?=^=== |\Z)", text)}
        found[name] = Block(name, what, has, tuple(also), {s.name: s for s in own}, parts)
    return found


def item(text):
    """The name of a number: Coins, RedKeys."""
    name = "".join(x[:1].upper() + x[1:] for x in re.findall(r"[A-Za-z][A-Za-z0-9]*", str(text)))
    if not name or len(name) > 24:
        raise ValueError(f'"{text}" is no name for a number')
    return name


def plain(text, most=120):
    text = " ".join(str(text).replace("\\n", "\n").replace("\n", " \n ").split(" ")).replace(" \n ", "\n").strip()
    text = "".join(c for c in text if c == "\n" or c.isprintable())
    if w.ASSET.search(text):
        raise ValueError(f"no addresses or ids in a text: {text[:40]}")
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0]


def nearest(word, options):
    """The allowed word he most likely means, or None."""
    word = str(word).casefold().strip()
    for x in options:
        if x == word or len(word) > 3 and (x.startswith(word) or word.startswith(x)):
            return x
    inside = [x for x in options if len(x) > 2 and re.search(rf"\b{x}", word)]
    return inside[0] if inside else (difflib.get_close_matches(word, options, 1, .75) or [None])[0]


SHADES = dict(navy="blue", crimson="red", scarlet="red", maroon="red", azure="cyan", aqua="cyan", emerald="green", olive="green", indigo="violet", lavender="violet", rose="pink", cream="beige", bronze="brown", amber="orange", golden="gold", rainbow="magenta", transparent="white", clear="white", dark="black", light="white", stone="grey", wooden="brown", wood="brown", metal="silver")


def read(s, value):
    """One setting as it may be: the nearest allowed value for one that is a little off. A ValueError only where nothing is near."""
    kind = s.kind
    if m := re.fullmatch(r"(-?[\d.]+)\.\.(-?[\d.]+)", kind):
        if isinstance(value, bool):
            value = float(value)
        n = re.search(r"-?\d+(?:\.\d+)?", str(value).replace(",", ""))
        if not n:
            raise ValueError(f"{s.name} is a number from {m[1]} to {m[2]}")
        n = min(max(float(n[0]), float(m[1])), float(m[2]))
        return int(n) if n == int(n) else n
    if kind == "yes no":
        return str(value).casefold() not in ("no", "false", "none", "0", "", "off")
    if kind in ("color", "paint"):
        words_ = re.findall(r"[a-z]+", str(value).casefold().replace("gray", "grey"))
        if kind == "paint" and (not words_ or words_ == ["none"]):
            return "none"
        found = next((c for c in reversed(words_) if c in PALETTE), None) or next((SHADES[c] for c in words_ if c in SHADES), None)
        if not found:
            raise ValueError(f"{s.name} is one of {', '.join(PALETTE)}")
        return found
    if kind == "text":
        return plain(value)
    if kind == "item":
        return item(value) if str(value).strip().casefold() not in ("", "none") else ""
    if kind == "name":
        return "none" if str(value).casefold() in ("", "none") else re.sub(r"\W", "", str(value))
    if kind == "letter":
        key = w.KEYS.get(re.sub(r"[ _]", "", str(value).casefold())) or (str(value).upper() if re.fullmatch(r"[A-Za-z]", str(value)) else str(value))
        return key if key in w.api()["enums"]["KeyCode"] else s.default
    if kind in ("list", "items", "teams"):
        rows = value if isinstance(value, (list, tuple)) else re.split(r"\s*[,/]\s*", str(value)) if kind != "list" else [value]
        rows = tuple(dict.fromkeys(plain(x) if kind == "list" else item(x) for x in rows if str(x).strip()))[:dict(list=8, items=8, teams=4)[kind]]
        if len(rows) < (2 if kind == "teams" else 1):
            raise ValueError(f"{s.name} holds {2 if kind == 'teams' else 1} or more")
        return rows
    if kind == "goods":
        rows = []
        for x in value if isinstance(value, list) else [value]:
            x = x if isinstance(x, dict) else dict(name=str(x or ""))
            if not str(x.get("name") or "").strip():
                continue
            does = nearest(x.get("does") or "item", ("speed", "jump", "heal", "health", "trail", "item", "link")) or "item"
            low, high, usual = dict(speed=(1, 200, 24), jump=(1, 200, 14), heal=(1, 1000, 50), health=(1, 10000, 150), item=(1, 100000, 1)).get(does, (0, 100000, 0))
            row = dict(name=plain(x["name"], 28), price=read(Setting("price", "0..1000000", 0, ""), x.get("price", 10)), does=does, to=read(Setting("to", f"{low}..{high}", 0, ""), x.get("to") or usual))
            if does == "item":
                row["item"] = item(x.get("item") or row["name"])
            if x.get("was"):
                row["was"] = read(Setting("was", "0..1000000", 0, ""), x["was"])
            rows.append(row)
        if not rows:
            raise ValueError('items is a list of 1 to 6 like {"name": "Speed Potion", "price": 10, "does": "speed", "to": 24}')
        return tuple(rows[:6])
    if kind == "entries":
        rows = []
        for x in value if isinstance(value, list) else [value]:
            x = x if isinstance(x, dict) else dict(text=str(x or ""))
            does = nearest(x.get("does") or "page", ("page", "music", "sounds", "bag", "link")) or "page"
            text = plain(x.get("text") or does.title(), 24)
            rows.append(dict(text=text, does=does, **(dict(says=plain(x.get("says") or text, 300)) if does == "page" else {})))
        return tuple(rows[:6])
    options = kind.split()
    if isinstance(value, bool):
        value = options[1] if value and options[0] == "none" else options[0]
    v = nearest(value, options)
    if v is None:
        raise ValueError(f"{s.name} is one of {', '.join(options)}")
    return v


# ---- the plan -----------------------------------------------------------------------------
FAMILY = re.compile(r"(?i)\b(?:tycoon|obby|obstacle course|parkour|simulator|mini ?game|collection game|collecting game|racing game|survival arena|(?:whole |small |little |simple |entire )?game (?:where|with|in which|about))\b")
SYSTEM = re.compile(r"(?i)\b(?:collect\w*|gather\w*|pick\w*|sell\w*|upgrad\w*|shop\w*|checkpoint\w*|leaderboard\w*|scoreboard\w*|coin\w*|gem\w*|cash|money|dropper\w*|button\w*|buy\w*|chests?|keys?|treasure\w*|fight\w*|throw\w*|surviv\w*|targets?|earn\w*|timer\w*|lava|finish\w*|scores?|points?|win\w*|unlock\w*|enem\w+|wave\w*|race\w*)\b")


WHOLE = re.compile(r"(?i)^\W*(?:(?:hey|ok|please|can you|could you|i want you to|let's|i want|i'd like) ?)*(?:make|build|create|design|set up|put together|give me|do)?\b.{0,60}\b(?:game|obby|tycoon|arena|hunt|defen[cs]e|simulator|race|course|battle|showdown|quest|adventure|maze|parkour)\b.{0,12}\b(?:where|with|in which)\b")
PART = re.compile(r"(?i)\badd\b|\b(?:the|my|our|this|every|each|a hard) (?:\w+ )?(?:obby|game|tycoon|arena|race|course|quest|maze)\b")


def requested(text):
    """A whole small game, not one part of his."""
    if PART.search(text):
        return False
    return bool(FAMILY.search(text) and (len(SYSTEM.findall(text)) >= 2 or re.search(r"(?i)\b(?:tycoon|survival arena|(?:obby|game|obstacle course) (?:where|with|in which|about))\b", text)) or WHOLE.search(text) and len(SYSTEM.findall(text)) >= 1)


ASK = '''A hobby Roblox maker says what he wants next in his game. Build it out of finished blocks. You choose the blocks, set them and link them. You write no code.
{place}

THE BLOCKS. Settings with their usual value; leave out what stays as usual.
{blocks}

Most blocks also take
  look: color, size (0.4 to 5), motion ({motion}; only pickup, prop, sign, button), glow (yes), aura (sparkles smoke steam fire embers bubbles leaves), label (words above it)
  react, when it happens: sound ({sounds}), burst (sparkles confetti smoke dust splash fire), shake (yes: camera shake), message (text on the player's screen)
  gate: needs (the number he must have, like Coins), amount, takes (yes = he pays it)
  reward: gives (a number he gets, like Coins), worth (how much)
Numbers have plain names in the plural and are the same everywhere: a pickup with "gives": "Coins" and a door with "needs": "Coins" belong together.

LINKS. ["A", "B"] = each time A happens, B is set off for the same player. ["A", "B", 3] = three seconds later. Only blocks marked out can stand first, only blocks marked in can stand second. {also}

Answer with one JSON object and nothing else:
{{"name": "Coin Door", "blocks": [{{"block": "door", "name": "GoldDoor", "for": "his own words that this block does, copied", "set": {{"color": "blue"}}, "at": ""}}], "links": [], "code": [], "cannot": []}}
name: one word in CamelCase for each block, what he calls the thing. at: only if he says where: next to X, behind X, before X (in front of it), on X, above X, under X, around X. X is another block of yours.
code: [["his own words, copied", "exactly what has to happen, with which things"]] for what NO block can do. It is written as new code then, which often fails: use it only when no setting comes close to what he said.
cannot: [["his own words, copied", "why"]] for real money, his friends list, music or pictures from the store, other servers, things that happen on certain days.

- His sentence is about a game that has nothing in it yet but what is named above. What he talks about has to be there to be seen: for "the shop door should creak" make the door, already with the creak. For a change he wants ("faster", "bigger") choose a value that is clearly so.
- Everything he names must be in it: each thing, colour, number, condition, sound and moment. Nothing he did not say: no extra blocks, rewards, sounds or conditions.
- Leave out why he wants it ("so people can find it").
- When A causes B, link them. A thing that is set off by a link waits for it by itself.
- A sword or other tool is needed to beat an enemy: add one if beating it matters.

Examples.
"I want a blue door that only opens for people with 10 coins and shuts after five seconds"
{{"name": "Coin Door", "blocks": [{{"block": "door", "name": "CoinDoor", "for": "a blue door that only opens for people with 10 coins and shuts after five seconds", "set": {{"color": "blue", "needs": "Coins", "amount": 10, "seconds": 5}}}}], "links": [], "code": [], "cannot": []}}
"When you step on the red plate the bridge should fall apart and everything shakes"
{{"name": "Bridge Trap", "blocks": [{{"block": "button", "name": "RedPlate", "for": "you step on the red plate", "set": {{"style": "pad", "color": "red", "text": "Step"}}}}, {{"block": "platforms", "name": "Bridge", "for": "the bridge should fall apart and everything shakes", "set": {{"kind": "falls", "space": 0, "count": 4, "shake": "yes"}}, "at": "behind RedPlate"}}], "links": [["RedPlate", "Bridge"]], "code": [], "cannot": []}}
{game}
He says: {wish}'''
GAME = '''
He wants a whole small game. Plan it so that a player can go through it from the beginning to a clear end or goal: what he does, what he gets for it, what he spends it on. Everything a door, shop or machine needs must be earned somewhere in the game.
- An obby: platforms (several blocks of them for different kinds, "at": "after X"), checkpoint "at": "on X", hazard "at": "under X", and a zone with style finish "at": "on" the last platforms.
- Growing, mining, baking, selling: buttons with style plot, rock, oven, furnace, counter that need one number and give the next.
- A goal: quest, or a zone with style finish.
- Whoever falls or dies comes back at the last checkpoint he reached, and at the start of the game if there was none. That is always so and needs no block.
- Waves or rounds: timer linked to enemy or spawner.
'''
AUDIT = '''A Roblox maker said: "{wish}"
This is all that will be built, exactly. Every line really happens:
{told}

First write PLAY and in one or two sentences what a player sees and hears when he tries just what that sentence is about.
Then compare PLAY with the sentence. Is a thing, behaviour, property, colour, number, condition or moment that he asked for not there, or does something else happen than he said? The right name on a thing that does not do what he said is a miss. So is a thing he names that stands nowhere, also when it is only what the rest belongs to: the door for a sign at the door, the obby with its sections for a checkpoint after each section, the farm for a scarecrow in the farm. Other words for the same are no miss (beaten = dies, walk into = grab, at 5 and then over from 0 = every fifth). Neither are: why he wants it, how it should feel, small talk, how it is made, more than he asked for, and that this one is new while his is in his game.
{hints}Then answer OK, or one line for each miss, at most three:
MISSING "the whole phrase of his that is not fulfilled, copied" | what happens instead'''
FIX = '''

Your answer was:
{answer}

Wrong with it:
{faults}
Write the whole JSON object again.'''


def shelf():
    """The list the model gets: one line of what each is, one of its settings."""
    rows = []
    for b in blocks().values():
        common = {s.split("|")[0].strip() for part in ("look", "react", "gate", "reward") if part in b.has for s in COMMON[part].splitlines()}
        own = [s for s in b.settings.values() if s.name not in common or (b.name, s.name) in (("tool", "color"), ("pickup", "gives"))]
        marks = " ".join(x for x in ("in", "out", "look", "react", "gate", "reward") if x in b.has)
        rows.append(f"{b.name} ({marks or 'nothing more'}): {b.what}")
        rows += [f"    {s.name}: {s.kind.replace(' ', ' | ') if not re.match(r'[-.0-9]+$|text|color|paint|item|list|name|letter|goods|entries|teams', s.kind) else s.kind}"
                 f"{'' if s.default in ('', None) else ' = ' + shown(s.default)}  {s.doc}" for s in own]
    return "\n".join(rows)


def shown(v):
    return ("yes" if v else "no") if isinstance(v, bool) else ", ".join(map(str, v)) if isinstance(v, tuple) else str(v)


def prompt(text, place, game):
    also = " ".join(f'Also "{b.name[:1].upper() + b.name[1:]}.{name}" as in ["My{b.name.title()}.{name}", "B"]: {doc}.' for b in blocks().values() for name, doc in b.also)
    return ASK.format(place=place, blocks=shelf(), motion="spin bob sway wobble pulse drift", sounds=" ".join(SOUNDS), also=also, game=GAME if game else "", wish=text)


KINDS = dict(coin="pickup", gem="pickup", key="pickup", item="pickup", lava="hazard", spikes="hazard", trap="hazard", trampoline="bouncer", jumppad="bouncer", platform="platforms", bridge="platforms", elevator="mover", lift="mover", portal="teleporter", flag="checkpoint", sword="tool", potion="tool", weapon="tool",
             boss="enemy", monster="enemy", zombie="enemy", shopkeeper="npc", character="npc", guide="npc", car="vehicle", rain="weather", snow="weather", daynight="sky", lighting="sky", music="sounds", sound="sounds", label="display", hud="display", healthbar="display", counter="display", gui="display", countdown="timer", clock="timer",
             round="timer", area="zone", finish="zone", goal="zone", scenery="prop", decoration="prop", tree="prop", bench="prop", gate="door", dropper="machine", tycoon="machine", board="leaderboard", save="saving", doublejump="ability", sprint="ability", speedpad="boost", powerup="boost", explosion="effect", camera="effect")


def understood(text, reply, game=False):
    """The model's answer as a plan, and what was wrong with it. What is good is kept: one bad field never costs the whole plan."""
    m = re.search(r"\{.*\}", reply, re.S)
    try:
        data = json.loads(m[0] if m else "")
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        return None, ["the answer is no JSON object"]
    wrong, uses, names = [], [], {}
    for row in data.get("blocks") or ():
        if not isinstance(row, dict):
            continue
        kind = re.sub(r"[^a-z]", "", str(row.get("block")).casefold())
        given, extra = {}, {}
        if kind not in blocks():
            kind, known = nearest(kind, tuple(blocks())) or KINDS.get(kind) or next((v for k, v in KINDS.items() if k in kind), None), kind
            if not kind:
                wrong.append(f"there is no block {row.get('block')}")
                continue
            for s in blocks()[kind].settings.values():        # "lava" is a hazard, and its style too
                if known in s.kind.split():
                    extra[s.name] = known
        b, values = blocks()[kind], {}
        said_ = {}
        for part in (row, row.get("set")):      # models also write {"react": {"sound": ..}}, or the settings beside the name
            for key, value in part.items() if isinstance(part, dict) else ():
                if isinstance(value, dict) and key in ("look", "react", "gate", "reward", "settings"):
                    said_ |= value
                elif part is not row or str(key).casefold() in b.settings and key not in ("name", "for", "at", "block"):
                    said_[key] = value
        for key, value in (extra | said_).items():
            key = str(key).casefold()
            if key not in b.settings or value is None:
                continue                        # a wish for something it can't do shows when the plan is compared with his words
            try:
                given[key] = read(b.settings[key], value)
            except (ValueError, AttributeError, TypeError) as e:
                wrong.append(f"{row.get('name')}: {e}")
        for key, s in b.settings.items():
            values[key] = given.get(key, s.default)
        if b.name == "shop" and not values["items"]:
            values["items"] = (dict(name="Speed Potion", price=10, does="speed", to=24),)
        if b.name == "menu" and not values["entries"]:
            values["entries"] = (dict(text="Bag", does="bag"),)
        name = "".join(x[:1].upper() + x[1:] for x in re.findall(r"[A-Za-z]+", str(row.get("name") or b.name)))[:24] or b.name.title()
        if name.casefold() in TAKEN or name.casefold().rstrip("s") in TAKEN or name.casefold() == b.name:
            name = "The" + name if name.casefold() != "me" else "TheThing"
        first, n = name, 2
        while name.casefold() in [u.name.casefold() for u in uses]:
            name, n = first + "ABCDEFGHIJKLMNOPQRST"[n - 1], n + 1
        names.setdefault(str(row.get("name")).casefold(), name)
        names.setdefault(name.casefold(), name)
        uses.append(Use(b.name, name, values, str(row.get("for") or "").strip(), str(row.get("at") or "").strip(), frozenset(given)))
    links = []
    for row in data.get("links") or ():
        if not isinstance(row, (list, tuple)) or not 2 <= len(row) <= 3 or not all(isinstance(x, str) for x in row[:2]):
            continue
        a, _, event = row[0].partition(".")
        for x in (a, row[1].partition(".")[0]): # a link to an enemy that is in no block: then he meant one
            kind = re.sub(r"[^a-z]", "", x.casefold())
            kind = kind if kind in blocks() else KINDS.get(kind)
            if x.casefold() not in names and kind and kind not in ("shop", "menu"):
                uses.append(fresh(kind, "The" + kind.title(), Plan(text, "", tuple(uses))))
                names[x.casefold()] = uses[-1].name
        first, second = (next((u for u in uses if u.name == names.get(x.partition(".")[0].casefold())), None) for x in (a, row[1]))
        if not first or not second:
            wrong.append(f"a link names a block that is not there: {row}")
            continue
        event = nearest(event, [x.casefold() for x, _ in first.block.also]) if event and event.casefold() != "did" else None
        event = event.capitalize() if event else "Did"
        if "in" not in second.block.has:
            wrong.append(f"{second.name} is a {second.kind}, which can't be set off by a link")
        elif event == "Did" and "out" not in first.block.has:
            wrong.append(f"{first.name} is a {first.kind}, which can't set anything off")
        elif first is not second:
            seconds = re.search(r"\d+(?:\.\d+)?", str(row[2])) if len(row) > 2 else None
            links.append((first.name, event, second.name, min(600.0, float(seconds[0])) if seconds else 0))
    pairs = lambda key: tuple((str(x[0]).strip(), str(x[1]).strip()) for x in data.get(key) or () if isinstance(x, (list, tuple)) and len(x) == 2 and str(x[0]).strip())
    uses = [replace(u, at=re.sub(r"\w+(?=(?:\s+\d+)?$)", lambda m: names.get(m[0].casefold(), m[0]), u.at)) if u.at else u for u in uses]
    title = " ".join(re.findall(r"[A-Za-z0-9]+", str(data.get("name") or ""))[:4])[:32] or "New Part"
    plan = mended(Plan(text, title, tuple(uses), tuple(dict.fromkeys(links)), pairs("code"), tuple(x for x in pairs("cannot") if not SOLVED.search(x[1])), game=game))
    if not plan.uses and not plan.code and not plan.cannot:
        wrong.append("there is nothing in it")
    return plan, wrong


def fresh(kind, name, plan, quote="", at="", **set_):
    """A block the plan needs to work at all, as it usually is."""
    names = {u.name.casefold() for u in plan.uses}
    first, n = name, 1
    while name.casefold() in names:
        name, n = first + "BCDEFGH"[n - 1], n + 1
    b = blocks()[kind]
    values = {k: read(b.settings[k], set_[k]) if k in set_ else s.default for k, s in b.settings.items()}
    return Use(kind, name, values, quote, at, frozenset(set_))


def giver(name, plan, n):
    """A number that nobody can get in this game lies there to be picked up."""
    word = name.casefold()
    style = next((v for k, v in dict(coin="coin", cash="coin", money="coin", gold="coin", gem="gem", crystal="gem", diamond="gem", key="key", star="star", potion="potion", apple="fruit", fruit="fruit", berr="fruit", heart="heart", wood="box", box="box", crate="box").items() if k in word), "orb")
    one = name[:-1] if name.endswith("s") and not name.endswith("ss") else name
    return fresh("pickup", one, plan, style=style, gives=name, count=min(12, max(5, n)))


def course(uses, plan):
    """The way through an obby, always built alike: the platforms and ferries in a row, flags and traps on them, lava under them,
    the finish on the last one, and everything else on the ground beside it. The order is the model's, the places are ours."""
    by, place = {u.name.casefold(): u for u in uses}, {u.name: i for i, u in enumerate(uses)}

    def deep(u):                                # how many things he wants before it
        at, n = where(u), 0
        while at and at[1].casefold() in by and n < 40:
            u = by[at[1].casefold()]
            at, n = where(u), n + 1
        return n if n < 40 else 0
    order = sorted(uses, key=lambda u: (deep(u), place[u.name])) if not any(where(u) and u.kind == "platforms" and where(u)[1].casefold() in by and by[where(u)[1].casefold()].kind not in ("platforms", "mover", "checkpoint", "bouncer", "hazard", "boost", "prop") for u in uses) else list(uses)
    rows = [u for u in order if u.kind == "platforms" or u.kind == "mover" and u["style"] != "elevator" and u["way"] != "up"]
    solid = lambda x: x.kind == "platforms" and x["kind"] == "plain" and x["space"]
    if not any(map(solid, rows)):               # flags, ferries and traps need something that stays
        first = fresh("platforms", "FirstSteps", plan, count=4)
        rows.insert(0, first)
        order, uses = [first, *order], [first, *uses]
        place[first.name] = -1
    while not solid(rows[0]) and rows[0].kind == "mover":
        rows.append(rows.pop(0))
    for i in range(1, len(rows)):               # nobody can wait for a ferry on something that falls or vanishes
        if rows[i].kind == "mover" and rows[i - 1].kind == "platforms" and not solid(rows[i - 1]):
            x = rows.pop(i)
            rows.insert(1 + next(k for k, y in enumerate(rows) if solid(y)), x)
    if rows[-1].kind == "mover":                # a ferry leads somewhere
        i = max(k for k, x in enumerate(rows) if x.kind == "platforms")
        if i:
            rows.append(rows.pop(i))
    steps, last = [x for x in rows if x.kind == "platforms"], [x for x in rows if x.kind == "platforms"][-1]
    plain = [x for x in steps if x["kind"] == "plain" and x["count"] > 2 and x["space"]] or [max(steps, key=lambda x: (x["space"] > 0, x["count"]))]
    flags, traps, out, new, turned = [u for u in order if u.kind == "checkpoint"], 0, [], {}, set()
    firm = [x for x in steps if x["kind"] != "falls" and x["space"]]       # a flag has to stand on something that stays
    for a, b in zip(rows, rows[1:]):
        new[b.name] = f"after {a.name}"
    new[rows[0].name] = ""
    for u in order:
        if u.name in new:
            continue
        host = next((x for x in reversed(steps) if order.index(x) < order.index(u)), steps[0])
        if u.kind == "checkpoint":
            first = u is flags[0] and (START.search(u.name) or len(flags) > 1)
            if not firm:
                new[u.name] = ""
            elif first:
                new[u.name] = f"on {firm[0].name} 1"
            elif u is flags[-1] and END.search(f"{u.name} {u.quote}"):
                new[u.name] = f"on {firm[-1].name}"
            else:
                new[u.name] = f"on {firm[min(len(firm) - 1, len(firm) * flags.index(u) // max(1, len(flags) - 1) if len(flags) > 1 else len(firm) // 2)].name}"
        elif u.kind == "hazard" and u["style"] in ("lava", "acid") or u.kind == "hazard" and where(u) and where(u)[0] == "under":
            new[u.name] = f"under {steps[0].name}"
        elif u.kind == "hazard":
            if u["moves"] == "slides":          # on a small platform nobody gets past that
                turned.add(u.name)
            new[u.name], traps = f"on {plain[traps % len(plain)].name}", traps + 1
        elif u.kind == "zone" and (u["style"] == "finish" or END.search(f"{u.name} {u.quote}")):
            new[u.name] = f"on {last.name}"
        elif u.kind == "boost" and u["what"] in ("jump", "gravity"):
            new[u.name] = ""                    # with that he would fly over the way
        elif u.kind in ("boost", "zone") and (where(u) or u.kind == "boost" and u["style"] != "none"):
            new[u.name] = f"on {host.name}"
        elif u.kind == "pickup" and where(u) and where(u)[0] in ("on", "above", "after") and u["begins"] == "once":
            new[u.name] = f"on {host.name}"
        else:
            new[u.name] = ""
    for u in uses:
        u = replace(u, at=new[u.name], **(dict(set=u.set | dict(moves="spins")) if u.name in turned else {}))
        if u.kind == "platforms" and u["kind"] == "blinks" and u["back"] < 4 and u["space"]:
            u = replace(u, set=u.set | dict(back=4))
        out.append(u)
    ends = [i for i, u in enumerate(out) if u.kind == "zone" and u.at == f"on {last.name}"]
    if not ends:
        out.append(fresh("zone", "Finish", replace(plan, uses=tuple(out)), style="finish", at=f"on {last.name}", message="You made it!", gives="Wins"))
    return out


def mended(plan):
    """Makes a plan that can be played out of nearly any answer: what is missing gets its usual value, what leads nowhere is left out."""
    plan = settled(plan)
    extra = [u.name for u in plan.uses if u.kind == "sounds" and u["kind"] not in SURE and not LISTENS.search(plan.text) and u["kind"] != "music" or u.kind == "saving" and not re.search(r"(?i)sav(?:e|es|ing)|keep|remember|come back|comes back|rejoin|visit|next time|progress|lose", plan.text)]
    if len(extra) < len(plan.uses):             # what he did not ask for and nobody can try here only makes the rest doubtful
        plan = replace(plan, uses=tuple(u for u in plan.uses if u.name not in extra), links=tuple(x for x in plan.links if x[0] not in extra and x[2] not in extra))
    uses, links = list(plan.uses), list(plan.links)
    here = lambda: replace(plan, uses=tuple(uses), links=tuple(links))

    def put(i, **more):
        uses[i] = replace(uses[i], set=uses[i].set | more)
    for i, u in enumerate(uses):                # a place that leads nowhere, an exit that is not there
        at = where(u)
        other = at and next((x for x in uses if x is not u and x.name.casefold() == at[1].casefold()), None)
        if u.at and (not other or "look" not in other.block.has or "look" not in u.block.has and u.kind != "sounds"):
            uses[i] = u = replace(u, at="")
        if other and other.kind == "teleporter" and other["to"].casefold() == u.name.casefold():
            uses[i] = u = replace(u, at="")         # the goal of a portal is somewhere else
        if u.kind == "teleporter" and u["to"] != "none":
            goal = next((x.name for x in uses if x is not u and x.name.casefold() == u["to"].casefold() and "look" in x.block.has), "none")
            put(i, to=goal)
        if u.kind == "display" and u["shows"] == "text" and not u["text"]:
            put(i, text=u.quote or u.name)
        if u.kind == "pickup" and u["bounces"] and not u["back"]:
            put(i, back=5)
        if u.kind == "boost" and u["style"] == "hidden" and any(b == u.name for _, _, b, _ in links) and not re.search(r"(?i)invisible|hidden|unseen|zone|area|field", plan.text):
            put(i, style="none")
        if u.kind == "boost" and u["to"] == {"speed": 16, "jump": 7.2}.get(u["what"]) or u.kind == "boost" and u["what"] == "jump" and "to" not in u.given:
            put(i, to=32 if u["what"] == "speed" else 20)
        if u.kind == "boost" and u["what"] == "heal" and u["to"] < 10:
            put(i, to=30)
        if u.kind == "enemy" and u["health"] > 400 and plan.game and u["health"] not in w.numbers(plan.text):
            put(i, health=400)                  # nobody hits a zombie four hundred times
        if u.kind == "button" and u["all"] and not (u["needs"] and u["gives"]):
            put(i, all=False)
        elif u.kind == "button" and u["all"]:
            put(i, amount=1)
        if u.kind == "button" and "color" not in u.given:
            put(i, color=dict(tree="green", plot="yellow", rock="cyan", furnace="orange", oven="orange", bench="brown", counter="blue", well="blue").get(u["style"], u["color"]))
        if u["sound"] not in (None, "none", *SURE) and u.kind not in ("sounds", "pickup", "shop", "chest") and not LISTENS.search(plan.text):
            put(i, sound="none")                # a sound he did not ask for, and nobody knows how it sounds
        if u["needs"] and u["needs"] == u["gives"] and u.kind != "machine":     # he would pay with it and get it back
            put(i, gives="")
    needs_house = next((i for i, u in enumerate(uses) if u.kind == "weather" or u.kind == "prop" and u["what"] == "ladder"), None)
    if needs_house is not None and re.search(r"(?i)\b(?:roofs?|buildings?|houses?|indoors|walls?|inside)\b", plan.text) and not any(u.kind == "prop" and u["what"] in ("house", "cave", "tower", "wall") for u in uses):
        uses.append(fresh("prop", "House", here(), what="house"))       # a roof to climb onto, or to be dry under
        if uses[needs_house].kind == "prop":
            uses[needs_house] = replace(uses[needs_house], at="next to " + uses[-1].name)
        else:
            plan = replace(plan, cannot=tuple(x for x in plan.cannot if not re.search(r"(?i)building|house|roof|indoors|inside", x[0])))
    given = lambda: {x for u in uses for x in (u["gives"], u["drops"], *[g.get("item") for g in (u["items"] or ()) if u.kind == "shop"]) if x}
    for i, u in enumerate(uses):
        if u.kind == "quest" and u["counts"] and (u["again"] or u["counts"] not in given()):
            source = next((x for x in uses if x.kind == "enemy" and (u["again"] or re.search(r"(?i)kill|beat|defeat|slain|enem|monster|zombie", u["counts"]))), None) or next((x for x in uses if x is not u and "out" in x.block.has and x.name.casefold().rstrip("s") == u["counts"].casefold().rstrip("s")), None)
            loose = next((k for k, x in enumerate(uses) if x.kind == "pickup" and "gives" not in x.given), None)
            if u["again"] and source is None:
                source = next((x for x in uses if u["counts"] in (x["gives"], x["drops"])), None)
            if any(b == u.name for _, _, b, _ in links) or source:      # it counts how often something happens
                put(i, counts="", begins="once")
                if source and not any(b == u.name for _, _, b, _ in links):
                    links.append((source.name, "Did", u.name, 0))
            elif loose is not None:
                put(loose, gives=u["counts"])
    for i, u in enumerate(uses):                # coins that come when a falling rock hits him: nobody plays that
        from_ = [x for x in links if x[2] == u.name]
        if plan.game and u.kind == "pickup" and from_ and all(next(x for x in uses if x.name == a).kind in ("spawner", "hazard") for a, _, _, _ in from_):
            links = [x for x in links if x not in from_]
            put(i, begins="once", back=u["back"] or 5)
    into = lambda name: any(b == name for _, _, b, _ in links)
    for i, u in enumerate(uses):                # what waits for a link that never comes begins by itself
        if into(u.name):
            continue
        if u["begins"] == "signal":
            put(i, begins="once")
        if u["opens"] == "signal":
            put(i, opens="near")
        if u["from"] == "signal":
            put(i, **{"from": "start"})
        if u.kind == "boost" and u["style"] == "none":
            put(i, style="pad")
        before_ = next((x for x in reversed(uses[:i]) if "out" in x.block.has and x.kind not in ("timer", "sky", "mover") and not any(a == u.name and b == x.name for a, _, b, _ in links)), None) or next((x for x in uses[i + 1:] if "out" in x.block.has and x.kind not in ("sky", "mover") and not any(a == u.name and b == x.name for a, _, b, _ in links)), None)
        if u.kind == "effect" and not u["every"] or u.kind == "quest" and not u["counts"]:
            if before_:
                links.append((before_.name, "Did", u.name, 0))
            elif u.kind == "effect":
                put(i, every=8)
            else:
                put(i, counts="Coins")
    links = [x for x in links if not (next(u for u in uses if u.name == x[0]).kind == "platforms" and next(u for u in uses if u.name == x[0])["kind"] == "blinks")]
    kind = {u.name: u.kind for u in uses}       # nobody is put into a car because he ran through a flag
    links = [x for x in links if not plan.game or kind[x[2]] != "vehicle" or kind[x[0]] in ("button", "npc", "shop", "menu")]
    for a, _, b, _ in links:                    # what counts to five needs five times to count
        i, target = next((i, u) for i, u in enumerate(uses) if u.name == a), next(u for u in uses if u.name == b)
        if target.kind == "quest" and not target["counts"] and target["target"] > 1:
            i = i[0]
            if uses[i]["once"]:
                put(i, once=False)
            if uses[i].kind == "chest" and not uses[i]["again"]:
                put(i, again=8)
            if uses[i].kind == "timer" and plan.game:        # nobody waits a quarter of an hour for the end
                if not w.numbers(plan.text) & {uses[i]["seconds"], uses[i]["seconds"] / 60}:
                    put(i, seconds=min(60, uses[i]["seconds"]))
                if target["target"] not in w.numbers(plan.text):
                    k = next(k for k, u in enumerate(uses) if u.name == b)
                    put(k, target=min(3, target["target"]))
    for i, u in enumerate(uses):                # spent on one thing and needed for another: there has to be more of it
        if u.kind == "pickup" and not u["back"] and u["begins"] == "once" and sum(u["gives"] in (x["needs"], x["coins"], x["counts"] if x.kind == "quest" else None) for x in uses if u["gives"]) > 1:
            put(i, back=5)
    beaten = [u for u in uses if u.kind == "enemy" and (u["drops"] or u["rage"] or any(a == u.name and e == "Did" for a, e, _, _ in links))]
    armed = next((i for i, u in enumerate(uses) if u.kind == "tool" and u["style"] in ("sword", "axe", "hammer", "wand", "rod")), None)
    if (beaten or plan.game and any(u.kind == "enemy" for u in uses)) and not any(u.kind == "tool" and u["damage"] for u in uses):
        if armed is None:
            uses.append(fresh("tool", "Sword", here()))
        else:
            put(armed, damage=25)
    if plan.game:
        kinds = [u.kind for u in uses]
        if "platforms" in kinds:                # an obby has a beginning and an end
            uses[:] = course(uses, here())
        elif not re.search(r"(?i)\b(?:behind|under|next to|beside|around|above|on top|in front|inside|beneath)\b", plan.text):
            for i, u in enumerate(uses):        # where he said nothing, everything gets room of its own. Only a vault keeps what is behind its door
                other = where(u) and next((x for x in uses if x.name.casefold() == where(u)[1].casefold()), None)
                if other and not (where(u)[0] == "behind" and other.kind == "door"):
                    uses[i] = replace(u, at="")
        want = {}
        for u in uses:                          # everything that is asked for can be had
            for name, n in [(u["needs"], u["amount"])] + [(u["counts"], u["target"])] * (u.kind == "quest") + [(u["coins"], sum(x["price"] for x in u["items"] or ()))] * (u.kind == "shop"):
                if name:
                    want[name] = max(want.get(name, 0), n or 1)
        for i, u in enumerate(uses):            # one chest with three gems is no way to ten
            if u.kind == "chest" and not u["again"] and u["gives"] and u["worth"] < want.get(u["gives"], 0):
                put(i, again=8)
            if u.kind == "npc" and u["once"] and u["gives"] and u["worth"] < want.get(u["gives"], 0):
                put(i, once=False)
        for name, n in want.items():
            if name not in given():
                loose = next((k for k, x in enumerate(uses) if x.kind in ("pickup", "machine") and "gives" not in x.given and x["gives"] not in want), None)
                if loose is not None:
                    put(loose, gives=name)
                else:
                    uses.append(giver(name, here(), n))
        if not any(u.kind in ("quest", "zone", "shop", "door", "chest", "enemy", "machine", "teleporter") for u in uses) and (first := next((u for u in uses if u.kind == "pickup"), None)):
            uses.append(fresh("quest", "Goal", here(), text=first["gives"], counts=first["gives"], target=first["count"], done="You win!"))
    return settled(here())


STARTS = dict(begins="signal", opens="signal", **{"from": "signal"})


def settled(plan):
    """What follows from the plan itself: a block that waits for a link does, and Coin and Coins are one number."""
    known, uses = {}, []

    def same(name):
        return known.setdefault(name.casefold().rstrip("s"), name) if name else name
    for u in plan.uses:
        s = dict(u.set)
        if any(b == u.name for _, _, b, _ in plan.links):
            for key, value in STARTS.items():
                if key in s and key not in u.given and not (u.kind == "hazard" and s["off"]):
                    s[key] = value if u.kind != "quest" or s["counts"] else s[key]
        for key, st in u.block.settings.items():
            if st.kind == "item":
                s[key] = same(s[key])
            elif st.kind == "items":
                s[key] = tuple(dict.fromkeys(same(x) for x in s[key]))
        if u.kind == "prop" and "color" not in u.given:
            s["color"] = PROP.get(s["what"], s["color"])
        if u.kind == "platforms" and "color" not in u.given and s["made"] != "metal":
            s["color"] = dict(wood="brown", stone="grey", glass="cyan", grass="green", ice="cyan")[s["made"]]
        if u.kind == "shop":
            s["items"] = tuple(x | dict(item=same(x["item"])) if x.get("item") else x for x in s["items"] or ())
        if u.kind == "npc" and s["needs"] and not s["thanks"]:
            s["thanks"] = "Thank you, {name}!"
        if u.kind == "display" and s["shows"] == "health" and s["style"] == "words" and not s["text"]:
            s["text"] = "Health"
        if u.kind == "display" and s["shows"] in ("number", "players", "speed") and not s["text"]:
            s["text"] = dict(number=s["number"], players="Players", speed="Speed")[s["shows"]]
        if u.kind == "enemy" and s["begins"] == "signal" and "back" not in u.given:
            s["back"] = 0                       # they come again with the next wave
        if u.kind == "display" and s["warns"] and (s["color"] in ("yellow", "gold", "orange") or "color" not in u.given):
            s["color"] = "green"
        if u.kind == "display" and s["below"] >= s["warns"] > 0:
            s["below"] = s["warns"] // 2
        if u.kind == "display" and s["below"] and s["color"] in ("red", "pink", "magenta"):
            s["color"] = "green"                # or nobody would see it flash red
        uses.append(replace(u, set=s))
    return replace(plan, uses=tuple(uses))


LISTENS = re.compile(r"(?i)sound|noise|\b(?:chimes?|bells?|dings?|rings?|creak\w*|thuds?|pops?|hums?|hear|loud|tune|music|ambien\w+|jingle|audio|squeak\w*|clink)\b")


def core(text):
    """What he wants, without why."""
    for m in re.finditer(r"(?i)\b(?:so|because|since)\b", text):
        if m.start() and w.PURPOSE.match(text[m.start():]):
            return text[:m.start()]
    return text


def holes(plan):
    """Numbers and colours of his that stand nowhere in the plan."""
    wrong = []
    said = json.dumps([[shown(v) if not isinstance(v, tuple) else json.dumps(v) for v in u.set.values()] for u in plan.uses] + [list(plan.code), list(plan.cannot), [x[3] for x in plan.links]]).casefold()
    have = {float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", said)}
    for n in sorted(w.numbers(plan.text)):
        if not {n, n * 60, n * 3600, n / 100, 100 - n} & have:
            wrong.append((next((x for x in w.words(plan.text) if x == f"{n:g}" or w.SMALL.get(x) == n), f"{n:g}"), "nothing is set to that number"))
    for c in w.COLORS:
        if re.search(rf"\b{c}\b", core(plan.text).casefold()) and c.replace("gray", "grey") not in said + told(plan).casefold():
            wrong.append((c, "nothing has that colour"))
    if plan.game:                               # what he gathers has to be good for something
        used = {x for u in plan.uses for x in (u["needs"], u["counts"], u["coins"]) if x} | {x for u in plan.uses if u.kind == "leaderboard" for x in u["shows"]} | {u["number"] for u in plan.uses if u.kind == "display" and u["shows"] == "number" and re.search(r"(?i)coin|point|score|cash|money|win|star", u["number"])}
        for u in plan.uses:
            if u.kind == "button" and not u["gives"] and not any(a == u.name for a, _, _, _ in plan.links):
                wrong.append((u.name, f"{u.name} does nothing for the player. Give it \"gives\", or link it to what it sets off"))
            if u["gives"] and u.kind == "pickup" and not any(a == u.name for a, _, _, _ in plan.links) and u["gives"] not in used and u["gives"] not in [x[0] for x in wrong]:
                wrong.append((u["gives"], f"{u['gives']} are good for nothing. The door, chest, shop, button or npc where he spends or brings them needs \"needs\": \"{u['gives']}\", or a quest counts them"))
    return wrong


def where(u):
    m = re.fullmatch(r"(?i)(next to|beside|behind|before|in front of|on top of|on|above|under|below|around|after|near|at|inside|in)\s+(?:the )?(\w+)(?:\s+(\d+))?", u.at)
    if not m:
        return None
    way = {"beside": "next to", "near": "next to", "at": "next to", "in front of": "before", "on top of": "on", "below": "under", "inside": "on", "in": "on"}.get(m[1].casefold(), m[1].casefold())
    return way, m[2], int(m[3]) if m[3] else 0


# ---- where everything stands -----------------------------------------------------------------
CHANGE = '''This stands in a Roblox place, made of finished blocks for a maker who said: {wish}
As a plan:
{plan}
It does this:
{told}

THE BLOCKS. Settings with their usual value.
{blocks}
Most blocks also take color, size (0.4 to 5), motion (spin bob sway wobble pulse drift), glow, aura, label, sound ({sounds}), burst, shake, message, needs, amount, takes, gives, worth.

Now he says: {words}
Write the whole plan again as one JSON object of the same form, with only what he names changed. Every other block, name, setting, link and "at" stays exactly as it is. No other text.'''


def slim(plan):
    """A plan as the model writes it."""
    def value(v):
        return ("yes" if v else "no") if isinstance(v, bool) else list(v) if isinstance(v, tuple) else v
    return json.dumps(dict(name=plan.name, blocks=[{"block": u.kind, "name": u.name, "for": u.quote, "set": {k: value(u.set[k]) for k in sorted(u.given)}, **({"at": u.at} if u.at else {})} for u in plan.uses],
                           links=[[a if e == "Did" else f"{a}.{e}", b, *([s] if s else [])] for a, e, b, s in plan.links], code=[], cannot=[]), ensure_ascii=False)


def changed(ask, old, text, others):
    """The next version of a build of blocks, with only what he named different. Gives it and the names that changed, or None."""
    was = old.plan
    reply = ask(CHANGE.format(wish=was.text, plan=slim(was), told=told(was), blocks=shelf(), sounds=" ".join(SOUNDS), words=text))
    plan, wrong = understood(text, reply, was.game)
    if not plan or not plan.uses:
        return None, []
    before_ = {u.name: u for u in was.uses}
    # A block he did not name, and that says the same as before, is the same down to the last setting
    uses = tuple(replace(u, quote=before_[u.name].quote, given=before_[u.name].given, set=before_[u.name].set) if u.name in before_ and tell(u, plan) == tell(before_[u.name], was) and u.kind == before_[u.name].kind else u for u in plan.uses)
    plan = replace(plan, name=was.name, text=was.text, uses=uses, code=(), cannot=was.cannot, left=was.left, key=was.key)
    names = [u.name for u in plan.uses if u.name not in before_ or u.set != before_[u.name].set or u.at != before_[u.name].at] + [n for n in before_ if n not in [u.name for u in plan.uses]]
    gone = [(n, "nothing is set to that number") for n in map(str, w.numbers(text)) if not set(w.numbers(text)) & {float(x) for x in re.findall(r"\d+(?:\.\d+)?", told(plan))}]
    made = assembled(plan, others, old.origin, old=was)
    if not made.tree or any(made.verdicts) or made.faults or gone:
        return None, names
    if old.code:                                # his new code beside the blocks stays as it was
        made = with_code(made, old.code)
    return made, names


def footprint(u):
    """How much ground a block takes, and how high it is."""
    s, z = u.set, u["size"] or 1
    wide = dict(door=(s.get("width", 8) + 12, 8, 12), button=(9, 8, 5), zone=(s.get("width", 0) + 3, s.get("width", 0) + 3, 9), pickup=(8, 6, 4), chest=(6, 5, 4), mover=(s.get("width", 0) + 2, s.get("width", 0) + 2, 2), bouncer=(13, 13, 3),
                hazard=(s.get("width", 0) + 2, (s.get("long", 0) if s.get("style") in ("lava", "acid", "fire", "spikes") else 4) + 2, 3), teleporter=(9, 9, 1), checkpoint=(7, 7, 8), spawner=(s.get("width", 0) + 4, s.get("width", 0) + 4, 30),
                boost=(s.get("width", 0) + 3, s.get("width", 0) + 3, 3), npc=(5, 5, 6), enemy=(6, 6, 6), shop=(len(s.get("items") or ()) * 7 + 2, 7, 12), machine=(30, 20, 12), leaderboard=(17, 3, 13), teams=(len(s.get("teams") or ()) * 12, 12, 10),
                sign=(13, 3, 10), effect=(2, 2, 3), prop=(8, 8, 8)).get(u.kind, (2, 2, 2))
    if u.kind == "pickup":
        n = s["count"]
        if s["spread"] == "circle":
            wide = (2 * (3 + n * .6) + 4,) * 2 + (4,)
        elif n > 1:
            wide = (min(n, 6) * 5 + 2, math.ceil(n / 6) * 5 + 3, 4)
    if u.kind == "enemy":
        n = s["count"]
        wide = ((min(n, 4) * 6 + (18 if s["moves"] == "patrol" else 0)), math.ceil(n / 4) * 6, 6)
    if u.kind == "mover":
        far = s["studs"]
        wide = dict(up=(wide[0], wide[1], far), side=(wide[0] + far, wide[1], 2), away=(wide[0], wide[1] + far, 2))[s["way"]]
    if u.kind == "hazard" and s["moves"] in ("spreads", "slides", "spins"):
        wide = (max(wide[0], 8) * (2 if s["moves"] == "slides" else 1), max(wide[0], wide[1]) if s["moves"] == "spins" else wide[1], 3)
    if u.kind == "vehicle":
        wide = (s["count"] * 10, 18, 4)
    if u.kind == "prop":
        n, across = s["count"], s["width"]
        each = dict(bench=(8, 4, 5), sofa=(8, 4, 5), lamp=(3, 3, 11), campfire=(7, 7, 3), tree=(9, 9, 16), bush=(6, 5, 4), flower=(3, 3, 3), rock=(8, 5, 4), crystal=(5, 3, 6), fence=((across or 20) + 2,) * 2 + (4,), bridge=(9, (across or 24) + 18, 7), ladder=(3, 3, 16), house=(22, 20, 12),
                    cave=(24, 20, 14), tower=(16, 16, 31), waterfall=(21, 11, 21), pond=((across or 14) + 3,) * 2 + (1,), fountain=(12, 12, 7), statue=(6, 6, 10), flag=(6, 3, 14), windmill=(20, 11, 25), scarecrow=(7, 3, 9), barrel=(4, 4, 4), arch=(18, 4, 16),
                    cloud=(16, 8, 1), butterfly=(12, 10, 6), ring=((across or 14) + 2,) * 2 + (1,), table=(7, 5, 4), wall=((across or 16) + 1, 3, 10), path=(7, (across or 24) + 1, 1), mushroom=(7, 7, 6), pillar=(5, 5, 14), ramp=(10, 26, 13))[s["what"]]
        wide = (each[0] * min(n, 5), each[1] * math.ceil(n / 5), each[2])
    if u.kind == "platforms" and s["space"] == 0:
        wide = (s["width"] + 1, s["width"] * s["count"] + 1, 1)
    return tuple(x * z for x in wide)


class Ground:
    """Finds room: near the start first, nothing on the spawn, nothing in each other."""

    def __init__(self):
        self.taken = [(-9, -9, 9, 9)]

    def free(self, x, z, wide, deep, but=()):
        return all(x + wide / 2 + 1.5 <= a or x - wide / 2 - 1.5 >= c or z + deep / 2 + 1.5 <= b or z - deep / 2 - 1.5 >= d for i, (a, b, c, d) in enumerate(self.taken) if i not in but)

    def take(self, x, z, wide, deep):
        self.taken.append((x - wide / 2, z - deep / 2, x + wide / 2, z + deep / 2))

    def near(self, x0, z0, wide, deep, front=True):
        """The closest free place. In front of the player counts as nearer than beside or behind him."""
        best = None
        for reach in (39, 90, 160):
            for x in range(-reach, reach + 1, 2):
                for z in range(-reach, reach + 1, 2):
                    if abs(x) + wide / 2 > reach or abs(z) + deep / 2 > reach or not self.free(x, z, wide, deep):
                        continue
                    far = math.hypot(x - x0, z - z0) + (max(0, z + 10) * 1.2 if front else 0) + abs(x) * .01
                    if best is None or far < best[0]:
                        best = far, x, z
            if best:
                return best[1], best[2]
        raise pc.Trouble("There is no room for all of that in one build.")


SOLVED = re.compile(r"(?i)\balready (?:brings?|does|do|happens?|works?|puts?|sends?)\b")           # "not possible", because it is so anyway
START, END = re.compile(r"Start|Begin|First"), re.compile(r"(?i)final|finish|goal|\bend\b|\blast\b|\bwin|victory|trophy")


def laid(plan, old=None):
    """Gives every block its place. The route of an obby winds through the ground; what belongs to a thing stands by it.
    old: the version that stands there already. What did not get another place or size stays where it is."""
    ground, done, rects, stood, hosts = Ground(), {}, {}, {}, {}
    route = None                                # x, z, half the size of the last one, and the way: -1 away, 1 back
    by = {u.name.casefold(): u for u in plan.uses}

    def settle(u, x, z, y=0, area=None, more=()):
        wide, deep, _ = area or footprint(u)
        ground.take(x, z, wide, deep)
        rects[u.name.casefold()] = (x, z, wide, deep)
        done[u.name.casefold()] = replace(u, spot=(x, y, z), **dict(more))

    def onward(half, space):
        """The next place on the route, for something that reaches `half` studs from its middle. Columns go away from the start and back,
        and never closer to it than the first one, or he could jump straight to the end."""
        nonlocal route
        if route is None:
            route = [0, -(11 + half), half, -1]
            return route[0], route[1]
        x, z, last, way = route
        step = last + space + half
        if way < 0 and z - step - half < -78 or way > 0 and z + step + half > -9:
            x, way = x + step, -way
        else:
            z += way * step
        route = [x, z, half, way]
        return x, z

    def walk(u):
        s, spots = u.set, []
        for i in range(s["count"]):
            x, z = onward(s["width"] / 2, s["space"] if i else max(4, s["space"]))
            spots.append((x, 2 + i * s["climb"], z))
            ground.take(x, z, s["width"], s["width"])
        xs, zs = [p[0] for p in spots], [p[2] for p in spots]
        rects[u.name.casefold()] = ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2, max(xs) - min(xs) + s["width"], max(zs) - min(zs) + s["width"])
        done[u.name.casefold()] = replace(u, spots=tuple(spots))

    for u in plan.uses:
        o = next((x for x in old.uses if x.name == u.name and x.kind == u.kind and x.at == u.at and x["count"] == u["count"] and x["space"] == u["space"] and x["climb"] == u["climb"]), None) if old else None
        if o and (o.spots or "look" in o.block.has or o.kind in ("vehicle", "sounds")):
            wide, deep, _ = footprint(u)
            spots = o.spots or (o.spot,)
            x, z = (sum(p[i] for p in spots) / len(spots) for i in (0, 2))
            for p in spots:
                ground.take(p[0], p[2], *((u["width"] or 8, u["width"] or 8) if o.spots else (wide, deep)))
            rects[u.name.casefold()] = (x, z, wide, deep)
            done[u.name.casefold()] = replace(u, spot=o.spot, spots=o.spots, exit=o.exit)
    course = any(u.kind in ("checkpoint", "hazard", "zone", "mover", "platforms") and where(u) and by.get(where(u)[1].casefold()) and by[where(u)[1].casefold()].kind == "platforms" for u in plan.uses) or plan.game
    todo = sorted((u for u in plan.uses if u.name.casefold() not in done), key=lambda u: (u.kind != "platforms", u.kind != "zone" or u["style"] != "finish", u.kind == "hazard" and where(u) is not None, u["to"] not in (None, "none") and u.kind == "teleporter", where(u) is not None))
    while todo:
        before = len(todo)
        for u in list(todo):
            at = where(u)
            other = done.get(at[1].casefold()) if at else None
            if at and at[1].casefold() in by and not other:
                continue
            if at and at[0] == "after" and at[1].casefold() in hosts:       # after the bar that stands on the platforms: after these
                other = hosts[at[1].casefold()]
                at = (at[0], other.name, 0)
            if other and other.kind == "platforms" and at[0] in ("on", "after", "above") and u.kind not in ("platforms", "mover"):
                hosts[u.name.casefold()] = other
            todo.remove(u)
            wide, deep, high = footprint(u)
            if u.kind == "platforms" and (u["space"] or plan.game) and (u["count"] > 1 or course):
                walk(u)
                continue
            if u.kind == "platforms":
                z = -(11 + deep / 2)                                    # its near end faces the start
                x = next((x for i in range(75) for x in (2 * i, -2 * i) if ground.free(x, z, wide, deep)), None)
                if x is None:
                    x, z = ground.near(0, z, wide, deep)
                y = 4.2 if u["kind"] in ("falls", "blinks") else .6
                n, size = u["count"], u["width"]
                spots = tuple((x, y, z + ((n - 1) / 2 - i) * size) for i in range(n))
                settle(u, x, z, more=dict(spots=spots))
                done[u.name.casefold()] = replace(done[u.name.casefold()], spot=(0, 0, 0))
                continue
            if other:
                way, _, number = at
                ox, oz, ow, od = rects[at[1].casefold()]
                if other.kind == "platforms" and way in ("on", "after", "above"):
                    n, full = len(other.spots), stood.setdefault(other.name, set())
                    said, nearest_was = f"{u.name} {u.quote}", []

                    def nearest(i):                                 # one thing on each platform, as long as there are platforms
                        i = min((k for k in range(1, n + 1) if k not in full), key=lambda k: (abs(k - i), -k), default=i)
                        full.add(i)
                        nearest_was.append(i)
                        return i
                    want = min(number, n) if number else 1 if START.search(u.name) else n if END.search(said) or u.kind not in ("boost", "bouncer", "hazard", "button") else (n + 1) // 2
                    if u.kind == "mover" and way == "after":
                        u = replace(u, set=u.set | (dict(way="up", studs=min(u["studs"], 10)) if u["way"] == "up" else dict(studs=min(u["studs"], 16))))
                        gone = u["studs"] if u["way"] == "away" else 0        # it rides along the route, or to and fro across it
                        x, z = onward((u["width"] + gone) / 2, 3.5)
                        first = z + gone / 2 if gone else z
                        if route[3] > 0 and gone:           # on the way back the far end comes first
                            first = z + gone / 2
                        settle(u, x - (u["studs"] / 2 if u["way"] == "side" else 0), first, other.spots[-1][1] - .5, area=(u["width"], u["width"] + gone, 2))
                        continue
                    if u.kind == "checkpoint":
                        many = min(u["count"], max(1, n - 1))
                        ends = u["count"] == 1 and (number or START.search(u.name) or END.search(said))
                        picks = [want] if ends else [round(n * (i + 1) / (many + 1)) for i in range(many)]
                        picks = sorted({nearest(p) for p in picks})
                        spots = tuple((other.spots[max(0, p - 1)][0], other.spots[max(0, p - 1)][1] + .5, other.spots[max(0, p - 1)][2]) for p in picks)
                        done[u.name.casefold()] = replace(u, set=u.set | dict(count=len(picks)), spots=spots)
                        rects[u.name.casefold()] = (spots[0][0], spots[0][2], 7, 7)
                        continue
                    if u.kind == "pickup":
                        spots = tuple((other.spots[i % n][0] + (0 if i < n else 1.6), other.spots[i % n][1] + 3, other.spots[i % n][2]) for i in range(u["count"]))
                        done[u.name.casefold()] = replace(u, spots=spots)
                        rects[u.name.casefold()] = rects[at[1].casefold()]
                        continue
                    x, y, z = other.spots[nearest(want) - 1]
                    if u.kind in ("zone", "boost"):
                        u = replace(u, set=u.set | dict(width=min(u["width"], max(4, other["width"]))))
                    if u.kind == "hazard":                          # small and at the edge, or nobody gets past it
                        size = max(2, min(3, other["width"] // 2))
                        u, x = replace(u, set=u.set | dict(width=max(3, size), long=size)), x + other["width"] / 2 + 1
                    k = full and nearest_was[-1]
                    sideways = u.kind == "zone" and k > 1 and abs(other.spots[k - 1][2] - other.spots[k - 2][2]) < 1        # the gate faces who comes
                    settle(u, x, z, y + .5, more=dict(turn=90 if sideways else 0))
                    continue
                if other.kind == "checkpoint" and way in ("on", "after"):       # it would hide the pad, so it comes right behind it
                    way = "behind"
                elif way == "after" and plan.game and ground.free(ox, oz - od / 2 - deep / 2 - 1.6, wide, deep) and oz - od / 2 - deep > -110:
                    way = "behind"
                climbs = u.kind == "prop" and u["what"] == "ladder" and way in ("next to", "on", "above", "behind")
                if way in ("on", "above") and not climbs:
                    y = footprint(other)[2] + (0 if way == "on" else 1.5)
                    if other.kind == "prop" and other["what"] in ("house", "cave", "path", "pond", "ring", "fence"):
                        y = .4
                    if other.kind in ("zone", "hazard", "boost", "bouncer", "mover"):
                        y = 1.2
                    x, z = (ox, oz) if other.kind != "mover" else other.spot[0::2]
                    if other.kind == "prop" and other["what"] in ("house", "cave") and way == "on":
                        z -= 3
                    if u.kind == "sign" and way == "above":
                        y, z = y - 3, z + 1
                    done[u.name.casefold()] = replace(u, spot=(x, y, z))
                    rects[u.name.casefold()] = (x, z, wide, deep)
                    continue
                if way in ("under", "around"):
                    if u.kind == "hazard":
                        u = replace(u, set=u.set | {k: round(max(u[k], v + 10)) if k not in u.given else u[k] for k, v in (("width", min(60, ow)), ("long", min(60, od)))})
                        if other.kind == "platforms":       # under the whole route, and the way to the first one stays dry
                            all_ = [rects[x.name.casefold()] for x in done.values() if x.kind == "platforms" and x.spots] if plan.game else [rects[at[1].casefold()]]
                            left, right = min(r[0] - r[2] / 2 for r in all_) - 6, max(r[0] + r[2] / 2 for r in all_) + 6
                            far, near_ = min(r[1] - r[3] / 2 for r in all_) - 6, max(r[1] + r[3] / 2 for r in all_) - 1
                            ox, oz = (left + right) / 2, (far + near_) / 2
                            u = replace(u, set=u.set | dict(width=round(right - left), long=round(near_ - far)))
                    elif u.kind == "prop":
                        u = replace(u, set=u.set | dict(width=min(60, round(max(ow, od) + 6))))
                    elif u.kind in ("zone", "boost"):
                        u = replace(u, set=u.set | dict(width=min(60, round(max(ow, od) + 4))))
                    done[u.name.casefold()] = replace(u, spot=(ox, 0, oz))
                    rects[u.name.casefold()] = (ox, oz, u["width"] or ow, u["long"] or od)
                    ground.take(ox, oz, *footprint(u)[:2])
                    continue
                gap = 1.6
                if climbs:
                    way, gap = "behind", 0
                want = dict(behind=(ox, oz - od / 2 - deep / 2 - gap), before=(ox, oz + od / 2 + deep / 2 + gap)).get(way)
                if want and ground.free(*want, wide, deep):
                    settle(u, *want)
                elif want:
                    x, z = ox, want[1]
                    while not ground.free(x, z, wide, deep):
                        z += -2 if way == "behind" else 2
                        if abs(z) > 150:
                            x, z = ground.near(ox, oz, wide, deep, front=False)
                    settle(u, x, z)
                else:
                    settle(u, *ground.near(ox, oz, wide, deep, front=False))
                continue
            if "look" in u.block.has or u.kind in ("vehicle", "sounds"):
                if u.kind == "teleporter":
                    x, z = ground.near(0, -16, 10, 10)
                    settle(u, x, z, area=(10, 10, 1))
                elif u.kind == "checkpoint":
                    spots = []
                    for i in range(u["count"]):
                        x, z = ground.near(0, -20 - i * 14, 8, 8)
                        ground.take(x, z, 8, 8)
                        spots.append((x, 0, z))
                    done[u.name.casefold()] = replace(u, spots=tuple(spots))
                    rects[u.name.casefold()] = (spots[0][0], spots[0][2], 8, 8)
                else:
                    far = 30 if u.kind in ("enemy", "machine") else 14
                    x, z = ground.near(0, -(far + deep / 2), wide, deep)
                    first = {"mover": u["studs"] / 2 if u["way"] == "side" else 0}.get(u.kind, 0)
                    settle(u, x, z)
                    if u.kind == "mover":
                        done[u.name.casefold()] = replace(done[u.name.casefold()], spot=(x - first, 0, z + (u["studs"] / 2 if u["way"] == "away" else 0)))
            else:
                done[u.name.casefold()] = u
        if len(todo) == before:                 # a circle: the first of them, as he lists them, starts it and has no place of its own
            order = [u.name.casefold() for u in plan.uses]
            small = [u for u in todo if u.kind == "platforms" and any(x.name.casefold() == where(u)[1].casefold() and where(x)[1].casefold() == u.name.casefold() for x in todo)]
            first = small[0] if small else min((u for u in todo if order.index(where(u)[1].casefold()) >= order.index(u.name.casefold())), key=lambda u: order.index(u.name.casefold()))
            todo[todo.index(first)] = replace(first, at="")
    for u in plan.uses:                         # the exits last, when their goals have a place
        if u.kind == "teleporter" and done[u.name.casefold()].exit == (0, 0, 0):
            x, _, z = done[u.name.casefold()].spot
            goal, ey = done.get(u["to"].casefold()), 0
            if goal and goal.kind == "platforms":
                ex, ey, ez = goal.spots[0][0], goal.spots[0][1] + .5, goal.spots[0][2]
            elif goal and goal.kind == "prop" and goal["what"] in ("tower", "house", "cave"):
                ex, ez, ey = goal.spot[0], goal.spot[2] - (0 if goal["what"] == "tower" else 2), goal.spot[1] + (30.5 if goal["what"] == "tower" else .4)
            else:
                ex, ez = ground.near(*(goal.spot[0::2] if goal else (x + 26 if x <= 0 else x - 26, z - 12)), 10, 10, front=False)
                ground.take(ex, ez, 10, 10)
            done[u.name.casefold()] = replace(done[u.name.casefold()], exit=(ex - x, ey, ez - z))
    return replace(plan, uses=tuple(done[u.name.casefold()] for u in plan.uses)), max([40] + [math.ceil(max(abs(a), abs(b), abs(c), abs(d))) + 1 for a, b, c, d in ground.taken])


# ---- the Luau ----------------------------------------------------------------------------------
class Raw(str):
    """Luau as it stands."""


def lua(v):
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, dict):
        named = lambda k: k if re.fullmatch(r"[A-Za-z_]\w*", str(k)) else f"[{lua(k)}]"
        return "{" + ", ".join(f"{named(k)} = {lua(x)}" for k, x in v.items() if x is not None) + "}"
    if isinstance(v, (tuple, list)):
        return "{" + ", ".join(map(lua, v)) + "}"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.6g}"
    return "nil" if v is None else w.literal(v) if isinstance(v, str) else str(v)


def holds(rule, values):
    """The condition behind --if: name, !name, name=a|b, name!=a, a|b, joined with `and`, or with `or`."""
    def one(test):
        if m := re.fullmatch(r"(\w+)(!?=)(.+)", test):
            return (lua(values.get(m[1])).strip('"') in m[3].split("|")) == (m[2] == "=")
        if test.startswith("!"):
            return not one(test[1:])
        return any(values.get(x) not in ("", "none", 0, False, None, ()) for x in test.split("|"))
    return any(all(one(x) for x in part.split(" and ")) for part in rule.split(" or "))


def cut(text, values):
    """Only the lines that this setting needs, so that he finds no dead branches in his scripts."""
    out, stack = [], []
    for line in text.splitlines():
        bare = line.strip()
        if bare.startswith("--use "):
            if all(stack):
                out += [line[:len(line) - len(line.lstrip())] + x if x else x for x in cut(pieces()[bare[6:]], values).splitlines()]
        elif bare.startswith("--if "):
            stack.append(holds(bare[5:], values))
        elif bare == "--else":
            stack[-1] = not stack[-1]
        elif bare == "--end":
            stack.pop()
        elif all(stack):
            out.append(line)
    if stack:
        raise ValueError("an --if without --end")
    return "\n".join(out)


HEARTS = dict(trampoline="Mat", pad="Plate", mushroom="Cap", spring="Plate")
QUIET = dict(enemy=("sound", "shake"))              # these belong to another moment of it


def constants(u, plan):
    """Everything that stands in capitals in a block's Luau."""
    s = {k.upper(): v for k, v in u.set.items()}
    file, speed = SOUNDS.get(u["sound"], ("", 1))
    loop = LOOPS.get(u["kind"], ("", 1)) if u.kind == "sounds" else ("", 1)
    path = lambda f: f"rbxasset://sounds/{f}" if f else ""
    s |= dict(NAME=u.name, AT_X=u.spot[0], AT_Y=u.spot[1], AT_Z=u.spot[2], AT_TURN=u.turn, SPOTS=u.spots or False, EXIT=u.exit, SOUND_FILE=path(file), SOUND_SPEED=speed, LOOP_FILE=path(loop[0]), LOOP_SPEED=loop[1], PAINT="color" in u.given,
              HEART=HEARTS.get(u["style"], ""), MIDDLE=1.2)
    for k in ("SIZE", "GLOW", "AURA", "SOUND", "BURST", "MOTION", "LABEL"):
        s.setdefault(k, dict(SIZE=1, GLOW=False, LABEL="").get(k, "none"))
    s.setdefault("COLOR", "blue")
    if u.kind == "checkpoint":                  # one numbering for all of them, in the order of the way
        def deep(x):
            at, n = where(x), 0
            while at and n < 40:
                x = next((y for y in plan.uses if y.name.casefold() == at[1].casefold()), None)
                at, n = x and where(x), n + 1
            return n
        s["BEFORE"] = sum(x["count"] for x in plan.uses if x.kind == "checkpoint" and x is not u and (deep(x), plan.uses.index(x)) < (deep(u), plan.uses.index(u)))
    if u.kind == "platforms":
        s["GONE"] = gone_for(u, plan)
    if u.kind == "platforms" or u.kind == "checkpoint":
        s["SPOTS"] = u.spots or ((0, 0, 0),) * (u["count"] or 1)
    if u.kind == "shop":
        s["TINTS"] = tuple(list(PALETTE)[i * 3 % 18] for i in range(len(u["items"])))
    if u.kind == "teams":
        s["TINTS"] = tuple(x.casefold() if x.casefold() in PALETTE else c for x, c in zip(u["teams"], ("red", "blue", "green", "yellow")))
    if u.kind == "prop":
        s["STEP"] = footprint(replace(u, set=u.set | dict(count=1, size=1)))[0] + .5
    return s


def painted(value, build):
    return Raw(("rgb" if build else "Color3.fromRGB") + str(PALETTE[value]))


def locals_(code, u, values, build):
    """`local SECONDS = 5  -- why` for each setting that this code uses."""
    rows, used = [], set(re.findall(r"\b[A-Z][A-Z_]+\b", code))
    for key, value in values.items():
        if key not in used or re.search(rf"\blocal [\w, ]*\b{key}\b", code):
            continue
        s = u.block.settings.get(key.lower())
        if key == "COLOR" or s and s.kind in ("color", "paint"):
            value = painted(value, build) if value in PALETTE else None
        elif key == "TINTS":
            value = tuple(painted(x, build) for x in value)
        doc = ""
        if s and s.doc and not build:
            limits_ = s.kind.replace("..", " to ") if ".." in s.kind else s.kind.replace(" ", ", ") if " " in s.kind and s.kind != "yes no" else ""
            doc = "  -- " + (re.sub(r"\byes =", "true =", re.sub(r"\bno =", "false =", s.doc)) if s.kind == "yes no" else s.doc) + (f" ({limits_})" if limits_ else "")
        rows.append(f"local {key} = {lua(value)}{doc}")
    if "TEAM_COLORS" in used:                   # Team wants the old kind of colour, made out of ours
        rows.append("local TEAM_COLORS = false")
    return rows


NEED = [("rootof", "rootOf"), ("gap", "gap"), ("player", "playerOf"), ("tell", "tell")]


def script(u, plan, part, side):
    """One script of a block as it will stand in his place: what it is, its settings, and the code that these settings need."""
    values = constants(u, plan)
    flags = {k.lower(): v for k, v in values.items()} | dict(roars=u.kind == "enemy" and u["sound"] != "none")
    for name in QUIET.get(u.kind, ()):
        flags_inner = flags | {name: False}
    code = u.block.parts[part]
    if u.kind == "enemy":                       # its sound is the roar when it notices somebody, not the end of it
        code = code.replace("--use happened", cut(pieces()["happened"], flags | dict(sound=False, shake=False)))
    code = cut(code, flags)
    if not code.strip():
        return ""
    top = []
    if side == "server":
        have = lambda name: re.search(rf"(?:function|local) {name}\b", code)
        used = {n for n, call in NEED if re.search(rf"\b{call}\b", code) and not have(call)}
        if "shared." in code and not re.search(r"local shared\b", code) or "tell" in used:
            used.add("tell")
        if "gap" in used and not have("rootOf"):
            used.add("rootof")
        for n in ("player", "rootof", "gap", "tell"):
            if n in used and not have(dict(NEED)[n]):
                top.append(cut(pieces()[n], flags))
        whole = "\n".join(top) + code
        if re.search(r"\bPlayers\b", whole) and "local Players" not in whole:
            top.insert(0, 'local Players = game:GetService("Players")')
    whole = "\n".join(top + [code])
    axis = "0, 0, " if u["style"] == "saw" else "0, "
    whole = whole.replace("CFrame.Angles(@AXIS@, task.wait() * SPEED)", f"CFrame.Angles({axis}task.wait() * SPEED{'' if u['style'] == 'saw' else ', 0'})")
    find = []
    if part != "server in tool" or re.search(r"\b(?:block|build)\b", whole):
        find.append('local build = workspace:WaitForChild("@BUILD@")')
        find.append(f'local block = build:WaitForChild("{u.home}")')
        if re.search(r"\bheart\b", whole) and "local heart" not in whole:
            find.append("local heart = block.PrimaryPart" if "look" in u.block.has else "local heart = block")
    if side == "client":
        find = [x for x in find if re.search(rf"\b{x.split()[1]}\b", whole) or "build =" in x and re.search(r"\b(?:build|block)\b", whole)]
    rows = locals_(whole, u, values, False)
    head = f"-- {u.name}: {tell(u, plan)}"
    whole = re.sub(r"(?m)^(end\)?)\n(?=(?:-- |local |[a-z]+[.:\w]*\(|while |for |[A-Z]\w+\.))", r"\1\n\n", whole)       # air between the parts of it
    text = "\n".join([head, "", *(["-- Settings, change them as you like"] if any("  -- " in r for r in rows) else []), *rows, "", *find, whole])
    return text.replace("@BUILD@", plan.name) + "\n"


def numbers(plan):
    found = []
    for u in plan.uses:
        for key, s in u.block.settings.items():
            if s.kind == "item" and not (u.kind == "display" and u["shows"] != "number"):
                found.append(u[key])
            elif s.kind == "items":
                found += u[key]
        if u.kind == "shop":
            found += [x.get("item") for x in u["items"]]
    return tuple(dict.fromkeys(x for x in found if x))


def compiled(plan):
    """The whole plan as the sections studiowish.py knows: one build, and readable scripts for each block."""
    build, parts = [], {}
    for u in plan.uses:
        values = constants(u, plan)
        flags = {k.lower(): v for k, v in values.items()}
        rows = ["do"]
        rows.append(f'local block = make("{"Model" if "look" in u.block.has else "Folder"}", root, {{Name = "{u.home}"}})')
        events = (["Go"] if "in" in u.block.has else []) + (["Did"] if "out" in u.block.has else []) + [n for n, _ in u.block.also]
        rows += [f'make("BindableEvent", block, {{Name = "{n}"}})' for n in events]
        body = cut(u.block.parts.get("build", ""), flags)
        # a pickup on platforms knows its places already
        if u.kind == "pickup" and u.spots:
            body = body.replace("    local thing\n", "    at = v3(SPOTS[i][1], SPOTS[i][2], SPOTS[i][3])\n    local thing\n", 1)
        if u.kind == "teams":
            body = body.replace("TeamColor = TEAM_COLORS[i], ", "")
        rows += locals_(pieces()["build"] + body, u, values, True)
        rows.append(pieces()["build"])
        rows.append(body)
        if u.kind == "sounds":
            rows.append("block.Spot.Position = v3(AT_X, AT_Y + .5, AT_Z)")
        if "look" not in u.block.has and "react" in u.block.has and u["sound"] not in ("none", None) and u.kind not in ("tool", "vehicle"):
            rows.append("noise(block)")
        rows.append("end")
        build.append("\n".join(rows))
        for part, key in (("server", ("server", u.name, "")), ("client", ("client", u.name + "Screen", "")), ("server in tool", ("server", u.name + "Use", u.name))):
            if part in u.block.parts and (code := script(u, plan, part, "client" if part == "client" else "server")):
                parts[key] = code
    if plan.links:
        rows = ["-- Connections. What sets off what: when the first block says Did, the second one gets Go, for the same player.",
                "-- To link two blocks yourself, copy a line and change the names.", f'local build = workspace:WaitForChild("{plan.name}")']
        if any(plan.use(b).kind in ("teleporter", "tool", "boost", "npc", "pet", "vehicle") for _, _, b, _ in plan.links):
            rows += ['-- A clock or a lift sets things off for nobody in particular. Then it is for everybody', "local function forWhom(player, go)", '    for _, one in if player then {player} else game:GetService("Players"):GetPlayers() do go:Fire(one) end', "end"]
        for a, event, b, seconds in plan.links:
            person = plan.use(b).kind in ("teleporter", "tool", "boost", "npc", "pet", "vehicle")
            go = f"forWhom(player, build.{plan.use(b).home}.Go)" if person else f"build.{plan.use(b).home}.Go:Fire(player)"
            rows.append(f"build.{plan.use(a).home}.{event}.Event:Connect(function(player) {f'task.delay({seconds:g}, function() {go} end)' if seconds else go} end)")
        parts["server", "Connections", ""] = "\n".join(rows) + "\n"
    if (kept := numbers(plan)):
        parts["server", "Numbers", ""] = pieces()["numbers"].replace("@NUMBERS@", lua(kept)) + "\n"
    code = "\n".join(parts.values())
    if re.search(r"shared\.Screen", code):
        build.insert(0, pieces()["screenbuild"])
        parts["client", "Screen", ""] = pieces()["screen"].replace("@BUILD@", plan.name) + "\n"
    if '"Motion"' in code or any(u["motion"] not in (None, "none") or u["turns"] or u.kind == "prop" and u["what"] in ("flag", "windmill", "butterfly") for u in plan.uses):
        parts["client", "Motion", ""] = pieces()["motion"].replace("@BUILD@", plan.name) + "\n"
    parts["build", "Build", ""] = "\n".join(build)
    return tuple(sorted(parts.items(), key=lambda x: ("build server client module".split().index(x[0][0]), x[0][1])))


# ---- what it does, in words. This is what the card says and what the plan is compared with --------
def tell(u, plan):
    s, get = u.set, u.set.get
    many = lambda n, one: f"{n} {one}" + ("s" if n != 1 else "")
    links = [(a, e, d) for a, e, b, d in plan.links if b == u.name]
    source = " or ".join(dict(timer={"Began": f"{a} begins a round"}, enemy={"Saw": f"{a} notices a player"}, sky={"Dawn": "the sun rises"}, mover={"Began": f"{a} leaves a stop"}).get(plan.use(a).kind, {}).get(e) or happening(plan.use(a)) for a, e, _ in links)
    when = f"when {source}" if source else "never"
    c = get("color")
    big = "" if get("size") in (None, 1) else "big " if s["size"] > 1 else "small "
    look = f"a {big}{c} " if c else "a "
    text = dict(
        door=lambda: f"{look}{dict(door='door', gate='wooden gate', bars='gate of metal bars', fog='wall of fog', trapdoor='trapdoor on a raised deck', wall='secret wall that looks like the rest')[s['style']]}. " + (
            f"It stands open and {'shuts' if s['slow'] < 2 else 'slowly shuts'} " if s["starts"] == "open" else f"It {dict(slide='slides aside', swing='swings open', lift='lifts up', fade='fades away')[s['moves']]} ")
            + dict(near=f"when a player comes within {s['reach']} studs", touch="when a player runs into it", use="when a player presses a key at it", signal=when)[s["opens"]] + f", in {s['slow']} seconds" + (", and stays so" if not s["seconds"] else f", and goes back {s['seconds']} seconds " + ("after he is gone" if s["opens"] == "near" else "later")),
        button=lambda: f"{look}{dict(stand='button on a stand', pad='pad on the ground', lever='lever', bell='bell', rock='rock with ore', plot='field with plants', tree='tree', furnace='furnace', oven='oven', bench='workbench', counter='sales counter', well='well', machine='machine')[s['style']]} that players {'step on' if s['style'] == 'pad' else 'use with a key'} ({s['text']})"
            + (f", holding it {s['hold']} seconds" if s["hold"] else "") + (f", again after {s['wait']} seconds" if s["wait"] != 1 else "") + (f". It turns all his {s['needs']} into {s['worth']} {s['gives']} each" if s["all"] else ""),
        zone=lambda: f"{dict(hidden='an invisible spot', pad=f'{look}area on the ground', ring=f'{look}ring on the ground', arch=f'{look}arch', finish='a finish gate with a chequered line')[s['style']]}, {s['width']} studs wide, that notices " + ("each player" if s["players"] == 1 else f"when {s['players']} players are in it together") + (" once" if s["once"] else "") + (f" and again every {s['every']} seconds while he stays" if s["every"] else ""),
        timer=lambda: f"a clock at the top of the screen, \"{s['text']}\", that counts down {s['seconds']} seconds " + (when if s["begins"] == "signal" else "from the start of the game") + (f", over and over with {s['pause']} seconds between" if s["again"] else "") + (f". It turns {s['warncolor']} with {s['warn']} seconds left" if s["warn"] else "") + (f" and beeps for the last {s['warn']} seconds" if s["beeps"] else ""),
        pickup=lambda: f"{s['count']} {big}{c} {s['style']}{'' if s['count'] == 1 or s['style'] == 'box' else 's'}{'es' if s['style'] == 'box' and s['count'] != 1 else ''} to walk into" + (f". They only appear {when}" if s["begins"] == "signal" else f", back after {s['back']} seconds" if s["back"] else ", gone for good when taken") + (f". They fly to a player within {s['magnet']} studs" if s["magnet"] else "") + (". Each time one appears it falls in from above and bounces a few times" if s["bounces"] else ""),
        chest=lambda: f"{look}{dict(chest='treasure chest', crate='crate', present='present')[s['style']]} whose lid opens in {s['slow']} seconds " + dict(use="when a player presses a key at it", near="when a player walks up", signal=when)[s["opens"]] + (", once for each player" if not s["again"] else f", for the same player again after {s['again']} seconds"),
        mover=lambda: f"{look}{s['style']} that carries players {dict(up='up and down', side='from side to side', away='away and back')[s['way']]}, {s['studs']} studs, {s['seconds']} seconds from stop to stop, with {s['stops']} stops and {s['wait']} seconds of rest at each" + (f". It goes one stop further {when}" if s["begins"] == "signal" else ""),
        platforms=lambda: (f"a {c}{made(s)} bridge of {s['count']} pieces" if s["space"] == 0 and s["count"] > 1 else f"{s['count']} {c}{made(s)}{' rotating' if s['turns'] else ''} platform{'s' if s['count'] > 1 else ''}" + (f", {s['space']} studs apart" if s["count"] > 1 else "")) + (f", each {s['climb']} studs higher" if s["climb"] else "")
            + dict(plain="", slippery=" of slippery ice", falls=f" that fall {s['delay']} seconds after {when[5:] if source else 'a player steps on them'}" + (", shaking first," if s["warns"] else "") + f" and are back {s['back']} seconds later", blinks=f" that vanish and come back: {s['back']} seconds there, {gone_for(u, plan):g} seconds gone" + (", flashing first" if s["warns"] else ""))[s["kind"]] + (f". All of them vanish for {s['back']} seconds {when}" if source and s["kind"] != "falls" else ""),
        bouncer=lambda: f"{look}{dict(trampoline='trampoline', pad='jump pad', mushroom='mushroom', spring='spring')[s['style']]}. Each time a player lands on it, it throws him {s['studs']} studs up" + (f" and forward at speed {s['ahead']}" if s["ahead"] else "") + (". In that moment it squashes flat, a squish, and springs back" if s["squish"] else ""),
        hazard=lambda: f"{c} {dict(lava='lava', acid='acid', spikes='spikes', laser='laser beam', saw='saw blade', bar='turning bar', fire='fire')[s['style']]}, {s['width']} studs wide, that " + ("kills at once" if s["damage"] >= 100 else "hurts nobody" if not s["damage"] else f"takes {s['damage']} health a second") + dict(still="", spins=", spinning", slides=", sliding to and fro", spreads=f", slowly spreading by {s['speed']} studs a second", rises=f", slowly rising by {s['speed']} studs a second")[s["moves"]]
            + (f". It is harmless for {s['off']} seconds and dangerous for {s['on']} in turns, flashing {s['warns']} seconds before" if s["off"] else "") + (f". It starts {when}" if s["begins"] == "signal" else ""),
        teleporter=lambda: f"{look}glowing {'portal' if s['style'] == 'portal' else 'pad with a ring'} with sparkles swirling over it that takes players to " + ("its exit pad" if s["to"] == "none" else "an exit pad at " + s["to"]) + (" and back" if s["twoway"] else ", one way") + (f", also {when}" if source else ""),
        checkpoint=lambda: f"{many(s['count'], 'checkpoint')} ({dict(flag='a flag on a pad', pad='a pad', arch='an arch')[s['style']]}): a player who dies comes back at the last one he reached. When he reaches it, it turns {s['lit']}" + (" and its flag waves" if s["style"] != "pad" else ""),
        spawner=lambda: f"{c} {dict(rock='rocks', ball='balls', crate='crates', fruit='fruit', meteor='burning meteors')[s['what']]} that fall from the sky " + (f"one every {s['every']} seconds" if s["begins"] == "once" else f"one each time {source}") + f", spread over {s['width']} studs, at most {s['most']} at once, each gone after {s['lasts']} seconds" + (f". One that hits a player takes {s['hurts']} health" if s["hurts"] else ""),
        tool=lambda: f"a {c} {s['style']} " + ("that every player has from the start" if s["from"] == "start" else f"that the player gets {when}") + f", with a pause of {s['wait']} seconds between two uses" + (f". A hit takes {s['damage']} health from an enemy" if s["damage"] else "") + (", with a shining trail behind the swing" if s["trail"] else "") + (f". It is used up after {many(s['uses'], 'use')}" if s["uses"] else ""),
        boost=lambda: (dict(none="", pad=f"{look}pad: ", ring=f"{look}ring on the ground: ", water="water to wade through: ", mud="mud to wade through: ", hidden="an invisible area on the ground: ")[s["style"]] or f"{when}: ") + dict(speed=f"the player walks at speed {s['to']} instead of 16", jump=f"the player jumps {s['to']} studs high instead of 7", gravity=f"the player has {s['to']} percent of the usual gravity", heal=f"the player gets {s['to']} health back", size=f"the player is {s['to']} percent of his size")[s["what"]]
            + ("" if s["what"] == "heal" else " while he is in it" if s["inside"] else f" for {s['seconds']} seconds" if s["seconds"] else " until he dies") + (", and the seconds left are on his screen" if s["shows"] else "") + (f". Also {when}" if source and s["style"] != "none" else ""),
        npc=lambda: f"a {big}friendly figure in {s['shirt']} clothes named {s['label'] or u.name}. " + ("He speaks when a player comes close" if s["talks"] == "near" else "A player talks to him with a key") + ": " + " / ".join(f'"{x}"' for x in s["says"]) + (" ({name} becomes the player's name)" if any("{name}" in x for x in s["says"]) else "") + (". He turns to a player who comes close and looks at him" if (s["talks"] == "near" or s["waves"]) and not s["wanders"] else "") + (". He waves with his arm when a player comes close" if s["waves"] else "") + (". He walks about around his place" if s["wanders"] else "")
            + (". A shining ! is above his head until the player has talked to him" if s["mark"] else "") + (f". He wants {s['amount']} {s['needs']}" + (" and takes them" if s["takes"] else "") + f", then says \"{s['thanks']}\"" if s["needs"] else "") + (f". He also speaks {when}" if source else ""),
        enemy=lambda: f"{s['count']} {big}{(c + ' ') if 'color' in u.given else ''}{s['style']}{'s' if s['count'] > 1 else ''} with {s['health']} health" + (" and a health bar" if s["bar"] else "") + dict(chase=f" that run after players within {s['sees']} studs at speed {s['speed']}", patrol=f" that walk to and fro at speed {s['speed']}", still=" that stand still")[s["moves"]] + (f" and hit for {s['damage']}, with a pause of {s['wait']} seconds after each attack" if s["damage"] else "")
            + (f". It glows red {s['warns']} seconds before it hits" if s["warns"] else "") + (". Below half its health it turns red and gets faster" if s["rage"] else "") + (". It fades in and out" if s["fades"] else "") + (f". Beating one gives {s['worth']} {s['drops']}" if s["drops"] else "") + (f". A beaten one is back after {s['back']} seconds" if s["back"] else "") + (f". They come {when}, and the beaten ones come again each time" if s["begins"] == "signal" else ""),
        pet=lambda: f"{look}{s['style']} that follows its player, {s['gap']} studs behind" + (f", with a delay of {s['lag']} seconds" if s["lag"] else "") + (f", named {s['called']}" if s["called"] else "") + (", shining" if s["glow"] else "") + ("" if s["begins"] == "once" else f". A player gets it {when}"),
        shop=lambda: "a shop counter with a price above each thing, only for play money: " + ", ".join(f"{x['name']} for {x['price']} {s['coins']}" + (f" (instead of {x['was']}, crossed out)" if x.get("was") else "") + f" ({dict(speed='speed ' + str(x['to']), jump='jumps ' + str(x['to']) + ' studs high', heal=str(x['to']) + ' health back', health=str(x['to']) + ' health in all', trail='a sparkling trail', item=str(x['to']) + ' ' + x.get('item', ''), link='sets off what is linked')[x['does']]})" for x in s["items"]),
        machine=lambda: f"{look}machine that drops a {s['what']} on a belt every {s['every']} seconds. Each earns {s['worth']} {s['gives']}" + (" by itself" if s["auto"] else ", waiting in a collector until the player steps on it") + (f". {many(s['upgrades'], 'upgrade')} at a button, the first for {s['price']} {s['gives']}, {'make each drop worth more' if s['better'] == 'worth' else 'make it work faster'}" if s["upgrades"] else ""),
        leaderboard=lambda: f"a board \"{s['title']}\" with the {many(s['top'], 'player')} of this server who have the {'least' if s['low'] else 'most'} {s['shows'][0]}" + (f", and {', '.join(s['shows'])} in the list at the top right"),
        quest=lambda: f"a counter on the screen, \"{s['text']} 0/{s['target']}\"" + (" with a bar that fills" if s["bar"] else "") + (f", that follows the player's {s['counts']}" if s["counts"] else f", one more each time {source}") + f". At {s['target']} it says \"{s['done']}\"" + (", and then it starts over from 0" if s["again"] else "") + (f". It appears {when}" if s["begins"] == "signal" else ""),
        display=lambda: f"on the screen, {dict(topleft='in the top left corner', topright='in the top right corner', top='at the top', bottom='at the bottom', left='at the left side', right='at the right side')[s['place']]}, in {c}: " + dict(health=dict(words="the player's health as a number", bar="the player's health as a bar", hearts="the player's health as five hearts")[s["style"]], number=f"his {s['number']}", text=f"\"{s['text']}\"", players="how many players are here", speed="how fast he moves")[s["shows"]] + (". It grows for a moment each time the number goes up" if s["pops"] else "")
            + (f". It turns yellow at {s['warns']} percent health or less" if s["warns"] else "") + (f". It flashes red at {s['below']} percent health or less" if s["below"] else "") + (f". It fades away after {s['fades']} seconds" if s["fades"] else "") + (f". It shows {when}" if s["begins"] == "signal" else ""),
        menu=lambda: f"a {c} button \"{s['text']}\" on the screen (or key {s['key']}) that opens a menu: " + ", ".join(f"\"{x['text']}\" " + dict(page=f"shows \"{x.get('says')}\"", music="turns only the music off and on", sounds="turns all sounds but the music off and on", bag="shows what he carries", link="sets off what is linked")[x["does"]] for x in s["entries"]),
        teams=lambda: f"the teams {', '.join(s['teams'])}, each with a pad and a banner in its colour where its players come back. " + ("New players are shared out evenly" if s["choose"] == "auto" else "A player joins one by stepping on its pad"),
        sky=lambda: ". ".join(x for x in ((f"a day with its night takes {s['minutes']} minutes, beginning at {s['hour']} o'clock" if s["minutes"] else f"it is always {s['hour']} o'clock" if s["begins"] == "once" else ""), f"fog, one sees {s['fog']} studs" if s["fog"] else "", f"everything looks {s['tint']}" if s["tint"] != "none" else "", f"a moon of size {s['moon']} instead of 11" if s["moon"] != 11 else "", f"this comes and goes {when}" if s["begins"] == "signal" else "") if x),
        weather=lambda: f"{dict(rain='rain', snow='snow', leaves='falling leaves', sand='a sandstorm')[s['kind']]} around every player, strength {s['strength']} of 10" + (f", growing from almost nothing over {s['builds']} seconds" if s["builds"] else "") + (f", falling {s['faster']} times as fast as usual" if s["faster"] > 1 else "") + (f", for {s['lasts']} seconds" if s["lasts"] else "") + ". Under a roof it stops for that player" + (f". It begins {when}" if s["begins"] == "signal" else ""),
        sounds=lambda: ("a place for his own music, silent until he pastes its Roblox sound id" if s["kind"] == "music" else f"a {'soft ' if s['volume'] <= .5 else ''}{s['kind']} sound that goes on") + dict(everywhere=" everywhere", place=f" within {s['width']} studs of its spot", high=f" for a player who is more than {s['width']} studs up")[s["where"]] + (f", fading in and out over {s['fade']} seconds" if s["fade"] else "") + (f", {when}" if s["begins"] == "signal" else ""),
        sign=lambda: f"{look}{dict(board='board on legs', post='sign on a post', wall='flat sign', arrow='sign with an arrow', note='paper note on a stand')[s['style']]} that says \"{s['text']}\"",
        prop=lambda: (f"{s['count']} {c} {plural(s['what'])}" if s["count"] > 1 else f"{look}{s['what']}") + dict(bench=" to sit on", sofa=" to sit on", ladder=" to climb, from every side", house=" with walls, a flat roof and a room to walk into", cave=" with a room to walk into", waterfall=" that players can walk through", windmill=" with turning sails", flag=" that waves", butterfly=" that fly about, wandering around", campfire=" that burns and gives light", tower=" with stairs to the top", lamp=" that gives light", bridge=" to walk over").get(s["what"], "") + (f", {s['width']} studs across" if s["width"] else "") + (f". It is not there at first and appears {when}" if s["begins"] == "signal" else ""),
        vehicle=lambda: f"{s['count']} {c} {s['style']}{'s' if s['count'] > 1 else ''} to sit in and drive, up to {s['speed']} studs a second" + (f". A player is put into it {when}" if source else ""),
        effect=lambda: "at its place " + (when if source else "") + (f" every {s['every']} seconds" if s["every"] else "") + (": a bright flash" if s["flash"] else "") + (": a harmless explosion" if s["blast"] else "") + (f": the screen fades to black for {s['dark']} seconds and back" if s["dark"] else ""),
        ability=lambda: dict(doublejump=f"players can jump once more in the air, with {s['power']} speed upwards" + (f", and glide down slowly for {many(s['floats'], 'second')} after it" if s["floats"] else ""), sprint=f"holding {s['key']} lets players run at speed {s['power']}" + (f" until they are out of breath after {s['stamina']} seconds, shown by a bar" if s["stamina"] else ""), glide=f"holding Space in the air lets players sink slowly, at speed {s['power']}", dash=f"{s['key']} throws the player forward at speed {s['power']}",
                             crouch=f"holding {s['key']} makes players crouch and walk slowly", landing=f"it happens at a player's feet when he lands after falling {s['power']} studs or more")[s["what"]],
        respawn=lambda: f"a player who dies is back after {s['seconds']} seconds" + (f". The seconds are counted down on his screen: \"{s['text']}\"" if s["shows"] else "") + (". The screen fades to black and back in" if s["dark"] else ""),
        saving=lambda: f"{', '.join(s['keeps'])} of each player are kept between visits, in the published game",
    )[u.kind]()
    if u.kind != "npc" and get("label"):
        text += f'. "{s["label"]}" stands above it'
    if get("motion") not in (None, "none"):
        text += (". Each of them " if s.get("count", 1) > 1 else ". It ") + dict(spin="spins, turning all the time", bob="bobs up and down", sway="sways slowly from side to side", wobble="wobbles", drift="drifts slowly from side to side", pulse="grows and shrinks a little all the time")[s["motion"]]
    if get("glow") and u.kind != "pet":
        text += ". It glows, it shines"
    if get("aura") not in (None, "none"):
        text += f". {s['aura'].title()} rise{'s' if s['aura'] in ('smoke', 'steam', 'fire') else ''} from it all the time"
    if get("needs") and u.kind != "npc" and not s.get("all"):
        text += f". Only for a player with {s['amount']} {s['needs']}" + (", which he pays" if s["takes"] else "")
    if get("gives") and u.kind != "machine" and not s.get("all"):
        text += f". The player gets {s['worth']} {s['gives']}" + (" the first time" if u.kind == "npc" and s["once"] else "")
    done = [x for x in ((f"a {s['sound']} sound" if get("sound") not in (None, "none") else ""), (f"a puff of {s['burst']}" if get("burst") not in (None, "none") else ""), ("the camera shakes" if get("shake") else ""), (f'"{s["message"]}" on the screen' if get("message") else "")) if x]
    if done:
        moment = dict(npc="When he has said it all", enemy="When it notices a player" if s.get("sound") != "none" or s.get("shake") else "When it is beaten", shop="With each purchase", tool="With each use", timer="At zero", mover="At each stop", quest="When it is done", ability="Each time", vehicle="When he gets in", sky="When it gets dark", effect="Then", machine="When it is collected", respawn="Then").get(u.kind, "When it happens")
        text += f". {moment}: " + w.join(done)
    return re.sub(r"\b1 (second|stud|piece|stop|platform)s\b", r"1 \1", re.sub(r"\ba (?=[aeio])", "an ", " ".join(text.split())))


def plural(word):
    return {"bench": "benches", "bush": "bushes", "house": "houses", "butterfly": "butterflies", "torch": "torches", "arch": "arches"}.get(word, word + "s")


def made(s):
    return "" if s["made"] == "metal" or s["kind"] in ("blinks", "slippery") else dict(wood=" wooden", stone=" stone", glass=" glass", grass=" grassy", ice=" icy")[s["made"]]


def gone_for(u, plan):
    """Platforms that blink on a way with jumps are there longer than gone, or nobody could get from one to the next."""
    return max(1, round(u["back"] / 3, 1)) if u["space"] and u["count"] > 1 and u["count"] * plan.game else u["back"]


def happening(u):
    """The moment a block tells the others about."""
    return dict(button=f"a player uses {u.name}" if u["style"] != "pad" else f"a player steps on {u.name}", zone=f"a player walks into {u.name}", timer=f"{u.name} is at zero", pickup=f"a player takes a {u.name}", chest=f"a player opens {u.name}", mover=f"{u.name} arrives at a stop", door=f"{u.name} moves", platforms=f"a piece of {u.name} falls" if u["kind"] == "falls" else f"a player steps on {u.name}",
                bouncer=f"a player jumps on {u.name}", hazard=f"{u.name} hurts a player", teleporter=f"a player goes through {u.name}", checkpoint=f"a player reaches {u.name}", spawner=f"something from {u.name} hits a player", tool=f"a player uses the {u.name}", boost=f"a player gets {u.name}", npc=f"{u.name} has said it all", enemy=f"a player beats {u.name}",
                shop=f"a player buys at {u.name}", machine=f"a player collects from {u.name}", quest=f"{u.name} is done", menu=f"a player chooses it in {u.name}", teams=f"a player joins a team", sky="it gets dark", vehicle=f"a player gets into {u.name}", effect=f"{u.name} happens", ability=f"a player uses {u.name}", respawn="a player dies").get(u.kind, u.name)


def told(plan):
    rows = [f"- {u.name}: {tell(u, plan)}" + (f". It stands {u.at}" if u.at else "") for u in plan.uses]
    rows += [f"- {a}{'' if e == 'Did' else '.' + e} sets off {b}" + (f" {s:g} seconds later" if s else "") for a, e, b, s in plan.links]
    if plan.game:
        rows.append("- Whoever dies or falls off comes back at the last checkpoint he reached, or at the start if there was none")
    rows += [f"- new code: {want}" for _, want in plan.code]
    rows += [f'- not possible: "{q}", {why}' for q, why in plan.cannot]
    return "\n".join(rows)


# ---- the checks: what a player does, and what has to be seen then ----------------------------------------
def held(u):
    return [f"set {u['needs']} to {3 if u['all'] else u['amount']}"] if u["needs"] and u.kind != "npc" else []


def hits(plan):
    return next((u for u in plan.uses if u.kind == "tool" and u["damage"]), None)


def clear(u, plan):
    """The first of its platforms with nothing on it."""
    if not u.spots or u["kind"] == "falls":
        return 1
    full = [spot[::2] for x in plan.uses if x is not u and x.kind != "platforms" for spot in (x.spots or (x.spot,)) if "look" in x.block.has]
    return next((i for i, spot in enumerate(u.spots, 1) if all(math.dist(spot[::2], x) > 4 for x in full)), 1)


def trigger(u, plan, bare=False, seen=()):
    """The steps after which this block says Did for the player. None: it can't be brought about, or not by him. bare: without gifts."""
    s, n = u.set, u.name
    gift = [] if bare else held(u)
    if u.kind == "button":
        gift = gift or ([] if bare or not s["all"] else [f"set {s['needs']} to 3"])
        return gift + ([f"touch {n}"] if s["style"] == "pad" else [f"use {n}"])
    if u.kind == "npc":
        gift = [] if bare or not s["needs"] else [f"set {s['needs']} to {s['amount']}"]
        times = 1 if s["needs"] else len(s["says"])
        return gift + ([f"use {n}" + (f" {times} times" if times > 1 else "")] if s["talks"] == "use" else ["leave", "wait 0.5", f"go near {n} 5", "wait 0.4"] * times)
    if u.kind in ("door", "chest") and s["opens"] != "signal":
        return gift + (["leave", "wait 0.5"] if s["opens"] == "near" else []) + [dict(use=f"use {n}", touch=f"touch {n}", near=f"go near {n} 3")[s["opens"]]]
    if u.kind == "zone":
        return ([f"friends {s['players'] - 1} on {n}"] if s["players"] > 1 else []) + ["leave", "wait 0.5", f"touch {n}"]
    if u.kind in ("timer", "platforms", "mover", "effect", "spawner", "sky") and s.get("begins") != "signal" and not (u.kind == "effect" and not s["every"]):
        return dict(timer=[f"wait {s.get('seconds', 0) + 2}"], platforms=[f"touch {n}{clear(u, plan)}"] if s.get("kind") == "falls" or s.get("kind") != "blinks" and (s.get("sound", "none") != "none" or s.get("burst", "none") != "none" or s.get("message") or s.get("shake") or any(a == n for a, _, _, _ in plan.links)) else None, mover=[f"wait {s.get('wait', 0) + s.get('seconds', 0) + 1}"], effect=[f"wait {s.get('every', 0) + 1}"],
                    sky=["set sky.time to 17.9", f"wait {max(1, round(s.get('minutes', 0) * .6))}"] if s.get("minutes") else None).get(u.kind)
    if u.kind == "enemy" and s["begins"] == "once":
        return [f"beat {n}1"] if hits(plan) else None
    if u.kind == "quest" and s["counts"]:
        return [f"set {s['counts']} to {s['target']}"]
    if u.kind == "hazard" and s["begins"] == "once":
        return [f"touch {n}Core"] + ([f"wait {s['off'] + 1}"] if s["off"] else [])
    if u.kind == "boost" and s["style"] != "none":
        return ["leave", f"touch {n}"]
    if u.kind == "tool" and s["from"] == "start":
        return [f"equip {n}", "swing"]
    if u.kind == "machine":
        return None if s["auto"] else [f"wait {round(s['every'] * 1.2 + 1)}", f"touch {n}Collector"]
    if u.kind == "teams":
        return [f"touch {s['teams'][-1]}Pad"] if s["choose"] == "pads" else None
    if u.kind == "spawner":
        return None                             # nobody can make a rock hit him
    if u.kind == "menu":
        i = next((i for i, x in enumerate(s["entries"], 1) if x["does"] == "link"), 0)
        return [f"use {n}", f"use Entry{i}"] if i else None
    if u.kind == "ability":
        return dict(doublejump=["jump twice"], sprint=[f"hold {s['key']}"], dash=[f"press {s['key']}"], crouch=[f"hold {s['key']}"], glide=["fall 200", "hold Space"], landing=[f"fall {max(s['power'] + 12, 30)}"])[s["what"]]
    if u.kind == "shop":
        return ([] if bare else [f"set {s['coins']} to {s['items'][0]['price']}"]) + [f"use {n}1"]
    simple = dict(pickup=f"touch {n}1", bouncer=f"touch {n}", teleporter=f"touch {n}In", checkpoint=f"touch {n}1", vehicle=f"use {n}" if s.get("count", 1) == 1 else f"use {n}1", respawn="die").get(u.kind)
    if simple and s.get("begins") != "signal":
        return gift + [simple]
    for a, event, b, seconds in plan.links:     # only the block before it can set it off
        if b == n and a not in seen:
            first = moment(plan.use(a), event, plan, bare, (*seen, n))
            if first is not None:
                times = s["target"] if u.kind == "quest" else 1
                own = [f"equip {n}", "swing"] if u.kind == "tool" else [f"wait {s['seconds'] + 1}"] if u.kind == "timer" else ["wait 0.4", f"touch {n}1"] if u.kind == "pickup" else [f"beat {n}1"] if u.kind == "enemy" else [f"touch {n}Core"] if u.kind == "hazard" else []
                if u.kind == "enemy" and not hits(plan):
                    return None
                return gift + again(plan.use(a), first, times) + ([f"wait {seconds:g}"] if seconds else []) + own
    return None


def again(u, steps, times):
    """The same moment several times: another coin each time, or a pause as long as the block needs."""
    if times == 1:
        return steps
    if u.kind == "pickup" and u["count"] >= times:
        return [x for i in range(times) for x in ([f"touch {u.name}{i + 1}"] if not i else ["wait 0.3", f"touch {u.name}{i + 1}"])]
    pause = dict(pickup=u["back"], button=u["wait"], enemy=u["back"], door=u["seconds"], tool=u["wait"], chest=u["again"], timer=u["pause"]).get(u.kind) or .5
    return [x for i in range(min(times, 40)) for x in ([f"wait {pause + .7:g}"] if i else []) + steps]


def moment(u, event, plan, bare=False, seen=()):
    """The steps to one of its events, not only Did."""
    if event == "Did":
        return trigger(u, plan, bare, seen)
    if u.kind == "enemy":
        return ["leave", "wait 1", f"go near {u.name}1 {max(3, min(u['sees'] - 6, 14)):g}"] if u["begins"] == "once" else trigger(replace(u, kind="effect", set=u.set | dict(every=0)), plan, bare, seen)
    if u.kind == "sky":
        return ["set sky.time to 5.9", f"wait {max(1, round(u['minutes'] * .6))}"] if u["minutes"] else None
    if u.kind in ("timer", "mover"):
        return [f"wait {u['wait'] + 1 if u.kind == 'mover' else 2}"] if u["begins"] == "once" else trigger(replace(u, kind="effect", set=u.set | dict(every=0)), plan, bare, seen)
    return None


def before(u):
    """What has to be so that its effect can be seen at all."""
    return ["set health to 20"] if u.kind == "boost" and u["what"] == "heal" else [f"set health to 60"] if u.kind == "npc" and False else []


def effect(u):
    """What is seen after a link set it off."""
    s, n = u.set, u.name
    if u.kind == "boost":
        return boosted(u)
    if u.kind == "sky":
        return (["sky.fog falls"] if s["fog"] else []) or ([f"{n}Events.times rises"])
    if u.kind == "hazard":
        return [f"{n}.{dict(spins='turning is yes', slides='moving is yes', spreads='width rises', rises='height rises').get(s['moves'])}"] if s["moves"] != "still" else ["wait 0.4", f"touch {n}Core", "me.health falls"]
    return dict(
        door=lambda: [f"{n}Leaf.open becomes {'no' if s['starts'] == 'open' else 'yes'} within {s['slow'] + 3:g}"], timer=lambda: [f"{n}.number falls"], chest=lambda: [f"{n}.turning is yes"], mover=lambda: [f"{n}.moving is yes"],
        prop=lambda: [f"{n}.there becomes yes"], pickup=lambda: [f"{n}1.there becomes yes"], platforms=lambda: [f"{n}1.y falls within {s['delay'] + 3:g}"] if s["kind"] == "falls" else [f"{n}1.gone becomes yes"], teleporter=lambda: [f"{n}In.there is yes", f"{n}Out.distance < 12"],
        spawner=lambda: [f"{n}Thing.count >= 1"], tool=lambda: [f'me.tools contains "{n}"'], npc=lambda: [f'{n}.text contains "{spoken(s["says"][0])}"'], enemy=lambda: [f"{n}1.y rises by at least 20"], pet=lambda: [f"{n}.count is 1", f"{n}.distance < {s['gap'] + 8}"],
        quest=lambda: [f"{n}.there becomes yes"] if s["begins"] == "signal" else [f"me.{n}Has rises"], display=lambda: [f"{n}.there becomes yes"], weather=lambda: [f"{n}.rate > 0", f"{n}.sparks becomes yes"], sounds=lambda: [f"{n}.playing becomes yes"], vehicle=lambda: ["me.sitting is yes"],
        effect=lambda: [f"{n}.times rises", *([f"{n}.glows becomes yes"] if s["flash"] else []), *(["Black.transparency falls"] if s["dark"] else [])])[u.kind]()


def spoken(text):
    """A piece of what he says without the player's name."""
    return max(re.split(r"\{name\}|\n|\"", text), key=len).strip()[:40]


def boosted(u):
    s = u.set
    if s["what"] == "speed":
        return [f"me.speed is {s['to']}"]
    if s["what"] == "jump":
        return [f"me.jump is {s['to']}"]
    if s["what"] == "heal":
        return [f"me.health rises by at least {min(70, s['to']) * .8:g}"]
    if s["what"] == "size":
        return ["me.size rises" if s["to"] > 100 else "me.size falls"]
    return ["me.Lift.there is yes"] if False else [f"me.weight is {s['to']}"]


def reacts(u):
    """Sound, puff, shake, words and reward right after the moment."""
    s, n = u.set, u.name
    thing = n + "1" if u.kind == "pickup" else n
    out = []
    if s.get("sound") not in (None, "none") and u.kind != "enemy":
        out.append(f"{thing}.playing becomes yes" if "look" in u.block.has or u.kind == "vehicle" else "sound.playing becomes yes")
    if s.get("burst") not in (None, "none") and s.get("aura") in (None, "none") and u.kind not in ("teleporter", "spawner") and not (u.kind == "hazard" and s["style"] == "fire") and not (u.kind == "door" and s["style"] == "fog"):
        out.append({"tool": "me.sparks becomes yes", "ability": "me.sparks becomes yes"}.get(u.kind, f"{thing}.sparks becomes yes"))
    if s.get("shake") and u.kind != "enemy":
        out.append("camera.shaking becomes yes")
    if s.get("message"):
        out.append(f'screen.text contains "{spoken(s["message"])}"')
    return out


def looks(u):
    """What is seen of it without doing anything."""
    s, n = u.set, u.name
    out = []
    if "color" in u.given and u.kind not in ("effect", "display", "menu"):
        first = n + "1" if u.kind in ("enemy", "spawner") and u.kind == "enemy" else n + "Thing" if u.kind == "spawner" else n
        if u.kind != "tool" and u.kind != "teams":
            out.append(f"{first}.color is {s['color']}")
    if s.get("motion") not in (None, "none"):
        out.append(f"{n}." + dict(spin="turning is yes", sway="turning is yes", wobble="turning is yes", bob="moving is yes", drift="moving is yes", pulse="size changes")[s["motion"]])
    if s.get("glow") and u.kind not in ("spawner",):
        out.append(f"{n}.glows is yes")
    if s.get("aura") not in (None, "none") and u.kind != "spawner":
        out.append(f"{n}.sparks is yes")
    if s.get("label") and u.kind != "npc":
        out.append(f'{n if u.kind not in ("pickup", "platforms", "checkpoint") else "Middle" if u.kind == "pickup" else n + "1"}.text contains "{spoken(s["label"])}"')
    return out


def checks(u, plan):
    """Every check of one block with these settings: lists of steps, each a play from the start."""
    s, n, did = u.set, u.name, f"{u.home}.times rises"
    way = trigger(u, plan)
    still = looks(u)
    plays = []
    if way and "out" in u.block.has and u.kind not in ("respawn",):
        plays.append([*before(u), *way, did, *([f"me.{s['gives']} rises by {'at least ' if u.kind == 'pickup' and s['count'] > 1 else ''}{s['worth'] * (3 if s.get('all') else 1)}"] if s.get("gives") and u.kind != "machine" else []), *reacts(u)])
    if s.get("needs") and u.kind != "npc" and way:
        less = [x for x in trigger(replace(u, set=s | dict(needs="", all=False)), plan) or ()]
        has = f"set {s['needs']} to {s['amount']}"
        sees = {"door": f"{n}Leaf.open is no"}.get(u.kind)
        plays.append(([f"set {s['needs']} to {s['amount'] - 1}"] if s["amount"] > 1 else []) + less + ["wait 1", f"{u.home}.times < 1", *([sees] if sees and s["starts"] == "shut" else []), "leave", "wait 1.2", has, *less, did] + ([f"me.{s['needs']} is 0"] if s["takes"] or s.get("all") else []))
    more = dict(door=door, zone=zone, timer=timer, pickup=pickup, mover=mover, platforms=platforms, bouncer=bouncer, hazard=hazard, teleporter=teleporter, checkpoint=checkpoint, spawner=spawner, tool=tool, boost=boost, npc=npc, enemy=enemy, pet=pet, shop=shop, machine=machine,
                leaderboard=leaderboard, quest=quest, display=display, menu=menu, teams=teams, sky=sky, weather=weather, sounds=sounds, sign=sign, prop=prop, vehicle=vehicle, effect=lambda *_: [], ability=ability, respawn=respawn, saving=saving, button=button, chest=chest).get(u.kind)
    plays += [x for x in more(u, plan, way) if x]
    if still and s.get("begins") != "signal":
        plays.append(still)
    return plays


def near_word(u, plan):
    return []


def door(u, plan, way):
    s, n = u.set, u.name
    if not way:
        return []
    other, usual = ("no", "yes") if s["starts"] == "open" else ("yes", "no")
    rows = [f"{n}Leaf.open is {usual}"] + ([f"go near {n} {s['reach'] + 14}", "wait 1", f"{n}Leaf.open is {usual}"] if s["opens"] == "near" else []) + way + [f"{n}Leaf.open is {other} within {s['slow'] + 3:g}"]
    if s["slow"] >= 2:
        rows = rows[:-1] + [f"wait {s['slow'] * .4:g}", f"{n}Leaf.moving is yes" if s["moves"] != "fade" else f"{n}Leaf.transparency changes", rows[-1]]
    if s["seconds"]:
        if s["opens"] in ("near", "touch"):
            rows.append("leave")
        rows += [f"wait {max(0, s['seconds'] - 1.5) if s['seconds'] > 2 else 0:g}", f"{n}Leaf.open is {other}", f"{n}Leaf.open is {usual} within {s['slow'] * 2 + 5 + min(s['seconds'], 3):g}"]
    else:
        rows += ["leave", "wait 8", f"{n}Leaf.open is {other}"]
    return [rows]


def button(u, plan, way):
    s = u.set
    return [[*way, f"{u.name}.times is 1", *way, f"{u.name}.times is 1", f"wait {s['wait'] + .5:g}", *(held(u) or ([f"set {s['needs']} to 3"] if s["all"] else [])), way[-1], f"{u.name}.times is 2"]] if s["wait"] >= 2 and s["wait"] <= 3600 else [[f'{u.name}.text contains "{spoken(s["text"])}"']]


def chest(u, plan, way):
    s = u.set
    if not way:
        return []
    rows = [*way, f"{u.name}.turning becomes yes" if False else f"{u.name}.turning is yes"]
    if s["gives"]:
        rows += ["leave", "wait 6", *way, f"{u.name}.times is 1"] + ([f"wait {s['again']}", "leave", *way, f"{u.name}.times is 2"] if 5 <= s["again"] <= 3600 else [])
    return [rows]


def zone(u, plan, way):
    s, n = u.set, u.name
    rows = [[*way, f"wait {s['every'] + .5:g}", f"{n}.times is 2"]] if s["every"] else [[*way, f"{n}.times is 1", *way[-3:], f"{n}.times is {1 if s['once'] else 2}"]]
    if s["players"] > 1:
        rows.append(["leave", f"touch {n}", "wait 1", f"{n}.times < 1", "leave", "wait 0.5", *way, f"{n}.times is 1"])
    return rows


def timer(u, plan, way):
    s, n = u.set, u.name
    begin = ["wait 2"] if s["begins"] == "once" else moment(u, "Began", plan)
    if begin is None:
        return []
    rows = [*begin, f'{n}.text contains "{spoken(s["text"])}"', f"{n}.number falls"]
    if s["warn"] and s["warn"] < s["seconds"]:
        rows += [f"wait {max(0, s['seconds'] - s['warn'] - 4)}", f"{n}.color is not {s['warncolor']}", f"{n}.color is {s['warncolor']} within 8", f"{n}.number <= {s['warn']}"] + (["sound.playing becomes yes"] if s["beeps"] else [])
    out = [rows]
    if s["again"]:
        out.append([*begin, f"wait {s['seconds'] + s['pause'] + 4}", f"{n}.number > {max(1, s['seconds'] - 8)}", f"{u.home}.times >= 1"])
    return out


def pickup(u, plan, way):
    s, n = u.set, u.name
    if s["begins"] == "signal":
        return [["wait 1", f"{n}.count is 0", *way[:-1], f"{n}.count is {s['count']}"]] if way else []
    rows = [f"{n}.count is {s['count']}", *way, f"{n}1.gone becomes yes"]
    if s["back"] and plan.game:                 # on his way he may take it twice
        rows += ["leave", f"{n}1.there is yes within {s['back'] + 5:g}"]
    elif s["back"] and s["back"] <= 3600:
        rows += ["leave", f"wait {max(0, s['back'] - 1.5):g}", f"{n}1.gone is yes", f"{n}1.there is yes within 4"] if s["back"] > 2 else ["leave", f"{n}1.there is yes within 6"]
    elif not s["back"]:
        rows += ["leave", "wait 10", f"{n}1.gone is yes"]
    out = [rows]
    if s["bounces"]:
        rows.append(f"{n}1.moving is yes")
    if s["magnet"]:
        out.append(["leave", "wait 1", f"go near {n}1 {max(2, s['magnet'] - 2.5):g}", f"{n}1.distance falls", f"{n}.times rises within 5"])
    return out


def mover(u, plan, way):
    s, n = u.set, u.name
    begin = [] if s["begins"] == "once" else moment(u, "Began", plan)
    if begin is None:
        return []
    each = s["studs"] / (s["stops"] - 1)
    rows = [*begin, f"{n}.moving is yes within {s['wait'] + 4:g}"]
    if s["begins"] == "once" and s["wait"] >= 1:
        rows += [f"{n}.moving is no within {s['seconds'] + 3:g}"] + ([f"wait {s['wait'] - 1.2:g}", f"{n}.moving is no"] if s["wait"] >= 2 else []) + [f"{n}.moving is yes within {s['wait'] + 3:g}"]
    out = [rows]
    if s["begins"] == "once":
        ride = [f"stand on {n}", f"wait {s['wait'] + s['seconds'] + 1:g}"]
        far = f"me.y rises by at least {each * .5:g}" if s["way"] == "up" else f"{n}.distance < {u['width'] * .5 + 4:g}"
        out.append([*ride, f"{n}.moving is yes within {s['wait'] + s['seconds'] + 3:g}", far])
    return out


def platforms(u, plan, way):
    s, n = u.set, u.name
    rows = [f"{n}.count is {s['count']}"] if s["count"] > 1 else [f"{n}1.there is yes"]
    if s["count"] > 2 and s["space"] and s["climb"]:
        rows.append(f"{n}2.y > {n}1.y")
    out = [rows]
    if s["turns"]:
        out.append([f"{n}1.turning is yes"])
    if s["kind"] == "falls" and way:
        hold = [f"wait {s['delay'] * .5:g}", f"{n}1.y > {u.spots[0][1] - 1.5 if u.spots else 0:g}"] if s["delay"] >= 1 else []
        out.append([*way, *hold, f"{n}1.y falls by at least 5 within {s['delay'] + 3:g}", "leave", f"{n}1.there is yes within {s['back'] + s['delay'] + 6:g}"])
        out.append([*way, f"{n}1.turning is yes"] if s["warns"] and s["delay"] >= .5 else [])
    elif s["kind"] == "blinks":
        out.append([f"{n}1.gone is yes within {s['back'] + 3:g}", f"{n}1.there is yes within {gone_for(u, plan) + 3:g}", f"{n}1.gone is yes within {s['back'] + 3:g}"])
    elif s["kind"] == "slippery":
        out.append([f"{n}1.friction < 0.05", f"{n}1.material is ice"])
    return out


def bouncer(u, plan, way):
    s, n = u.set, u.name
    return [["leave", f"touch {n}", f"me.y rises by at least {s['studs'] * .75:g}"], ["leave", f"touch {n}", f"{HEARTS[s['style']]}.height changes"] if s["squish"] else [], ["leave", f"touch {n}", f"me.velocity > {s['ahead'] * .8:g}"] if s["ahead"] else []]


def hazard(u, plan, way):
    s, n = u.set, u.name
    if not way:
        return []
    out = []
    if s["damage"]:
        hurt = "me.dead becomes yes" if s["damage"] >= 100 else f"me.health falls by at least {s['damage'] * .8:g}"
        out.append([*(way if s["begins"] == "signal" else [f"touch {n}Core"]), f"{hurt} within {s['off'] + 4:g}"])
    if s["moves"] != "still":
        out.append([f"{n}." + dict(spins="turning is yes", slides="moving is yes", spreads="width rises", rises="height rises")[s["moves"]]] if s["begins"] == "once" else way[:-1] + effect(u))
    if s["off"]:
        out.append([f"wait {s['on'] + 2:g}", f"{n}.color changes"])
    if s["begins"] == "signal" and s["damage"]:
        out.append([f"touch {n}Core", "wait 1.5", "me.health > 95", *way, "me.health falls"])
    return out


def teleporter(u, plan, way):
    n, goal, far = u.name, f"{u.name}Out", 14
    return [[*way, f"{goal}.distance < {far:g}", f"{n}In.distance > 6"], [*way, f"{goal}.distance < 14", "wait 2", "leave", "wait 0.4", f"touch {n}Out", f"{n}In.distance < 12"] if u["twoway"] else [], [f"{n}.glows is yes", f"{n}.sparks is yes"]]


def checkpoint(u, plan, way):
    s, n = u.set, u.name
    last = s["count"]
    rows = [f"touch {n}1", f"{n}1.color becomes {s['lit']}" if s["lit"] != s["color"] else f"{n}1.color is {s['lit']}"] + ([f"Flag1.turning is yes"] if s["style"] != "pad" else [])
    return [rows, [*(f"touch {n}{i}" for i in range(1, last + 1)), "respawn", f"{n}{last}.distance < 9"], ["respawn", f"{n}1.distance > 9"] if False else []]


def spawner(u, plan, way):
    s, n = u.set, u.name
    if s["begins"] == "signal":
        return []
    rows = [f"{n}Thing.count >= 1 within {s['every'] + 3:g}", f"{n}Thing.y falls" if False else f"{n}Thing.moving is yes within {s['every'] * 2 + 3:g}"]
    more = [f"wait {min(s['every'] * 3, s['lasts'] - .5) + .5:g}", f"{n}Thing.count >= {min(s['most'], max(1, int(min(s['every'] * 3, s['lasts'] - .5) / s['every'])))}"] if s["every"] <= 60 else []
    out = [rows, more]
    if s["hurts"] and s["width"] <= 12 and s["every"] <= 20:
        out.append([f"stand on {n}Under" if False else f"go under {n}", f"me.health falls within {s['every'] * 12 + 8:g}"])
    return out


def tool(u, plan, way):
    s, n = u.set, u.name
    if not way:
        return []
    own = f"{u.home}.times"
    rows = [*way, f"{own} is 1", "swing", f"{own} is 1", f"wait {s['wait'] + .4:g}", "swing", f"{own} is 2"] if s["uses"] != 1 else [*way, f"{own} is 1", "me.held is nothing"]
    out = [rows if s["wait"] >= .4 else [*way, f"{own} is 1"], [*way, f"{n}Trail.there" if False else "me.sparks becomes yes"] if s["trail"] else []]
    if s["uses"] > 1:
        out.append([*way, *(x for _ in range(s["uses"] - 1) for x in (f"wait {s['wait'] + .4:g}", "swing")), "me.held is nothing"])
    foe = next((x for x in plan.uses if x.kind == "enemy"), None)
    if foe and s["damage"] and s["from"] == "start" and foe["begins"] == "once":
        out.append([f"equip {n}", f"attack {foe.name}1", f"{foe.name}1.health falls by at least {min(s['damage'], foe['health']) * .8:g}"])
    return out


def boost(u, plan, way):
    s, n = u.set, u.name
    usual = dict(speed="me.speed is 16", jump="me.jump is 7.2", gravity="me.weight is 100").get(s["what"])
    if not way:
        return []
    if s["what"] == "heal":
        return [["set health to 20", *way, *boosted(u)]]
    out = [[*way, *boosted(u)]]
    if s["inside"] and usual:
        out[0] += ["wait 2", *boosted(u), "leave", usual]
    elif s["seconds"] and usual:
        out[0] += (["leave"] if s["style"] != "none" else []) + [f"wait {max(0, s['seconds'] - 2)}", *boosted(u), f"{usual} within 5"]
    if s["shows"]:
        out.append([*way, f"{n}Left.there becomes yes", f"{n}Left.number <= {s['seconds']}"])
    return out


def npc(u, plan, way):
    s, n = u.set, u.name
    hello = [f"use {n}"] if s["talks"] == "use" else ["leave", "wait 0.5", f"go near {n} 5"]
    out = []
    if (s["talks"] == "near" or s["waves"]) and not s["wanders"]:
        out.append(["leave", "wait 0.5", f"go near {n} 5", "wait 0.6", f"{n}.turn changes"])
    lines = [x for x in s["says"] if spoken(x)]
    out.append([x for line in lines for x in (*hello, f'{n}.text contains "{spoken(line)}"')])
    if any("{name}" in x for x in s["says"]):
        i = next(i for i, x in enumerate(s["says"]) if "{name}" in x)
        out.append([*(hello * (i + 1)), f'{n}.text contains "Player1"'])
    if s["waves"]:
        out.append(["leave", "wait 2", f"go near {n} 6", f"{n}.turning is yes", f"wait 1", f"{n}.turning is yes"] if not s["wanders"] else [])
        out.append(["leave", "wait 3", f"{n}.turning is no"] if False else [])
    if s["wanders"]:
        out.append([f"{n}.moving is yes within 5"])
    if s["mark"]:
        out.append([f'{n}.text contains "!"', *hello, "wait 5", "leave", f"{n}Mark.gone is yes within 6"])
    if s["needs"]:
        out.append([*([f"set {s['needs']} to {s['amount'] - 1}"] if s["amount"] > 1 else []), *hello, f"{n}.times < 1", f"set {s['needs']} to {s['amount']}", "wait 1", *hello, f'{n}.text contains "{spoken(s["thanks"])}"', f"{n}.times is 1", *([f"me.{s['needs']} is 0"] if s["takes"] else [])])
    if s["once"] and s["gives"] and not s["needs"] and way:
        out.append([*way, f"me.{s['gives']} is {s['worth']}", "wait 1", *way, f"me.{s['gives']} is {s['worth']}"])
    return out


def enemy(u, plan, way):
    s, n = u.set, u.name + "1"
    wake = [] if s["begins"] == "once" else moment(u, "Saw", plan)
    if wake is None:
        return []
    out, weapon = [[f"{u.name}.count is {s['count']}"] if s["begins"] == "once" else []], hits(plan)
    close = ["leave", "wait 1", *wake, f"go near {n} {max(4, min(s['sees'] - 5, 18)):g}"]
    if s["moves"] == "chase":
        out.append([*close, f"{n}.distance falls by at least {2:g} within {8 / s['speed'] + 4:g}" if False else f"{n}.distance falls within 6"])
    if s["moves"] == "patrol":
        out.append([*wake, f"{n}.moving is yes within 5"])
    if s["damage"]:
        strike = [*wake, f"go near {n} 1.5", *([f"{n}.color becomes red"] if s["warns"] else []), f"me.health falls by at least {min(s['damage'], 95) * .8:g} within {s['warns'] + s['wait'] + 3:g}"]
        out.append(strike)
        if s["wait"] >= 1 and s["damage"] * s["count"] < 50:
            out.append([*strike, f"wait {s['wait'] * .5:g}", f"me.health > {100 - s['damage'] * 1.6 * s['count']:g}"])
    if s["sound"] != "none" or s["shake"]:
        out.append(["leave", "wait 2", *wake, f"go near {n} {max(3, min(s['sees'] - 6, 14)):g}", *([f"{u.name}.playing becomes yes"] if s["sound"] != "none" else []), *(["camera.shaking becomes yes"] if s["shake"] and s["sound"] != "none" else [])])
    if s["fades"]:
        out.append([*wake, f"{n}.transparency changes", f"wait 1", f"{n}.transparency changes"] if s["style"] in ("slime", "spider") else [*wake, f"Head.transparency changes" if False else f"{n}.sees changes"])
    if weapon and way:
        beat = [*way, f"{n}.gone is yes", *([f"me.{s['drops']} rises by {'at least ' if s['count'] > 1 else ''}{s['worth']}"] if s["drops"] else [])]
        out.append(beat + ([f"wait {max(0, s['back'] - 3)}", f"{n}.there is yes within 6"] if s["back"] and s["back"] <= 600 and s["begins"] == "once" else []))
        if s["rage"]:
            hits_ = max(1, math.ceil(s["health"] / 2 / weapon["damage"]))
            out.append([*(x for x in way if not x.startswith("beat")), *([f"attack {n} {hits_} times"] if hits_ < 6 else [f"attack {n} {min(20, k)} times" for k in range(math.ceil(hits_ * 1.5), 0, -20)]), f"{n}.color becomes red"])
    return out


def pet(u, plan, way):
    s, n = u.set, u.name
    if s["begins"] == "signal":
        return []
    out = [[f"{n}.count is 1", "walk 22", f"wait {s['lag'] * 2 + 1:g}", f"{n}.distance < {s['gap'] + 5}", f"{n}.distance > {max(1, s['gap'] - 2.5):g}"], ["walk 15", f"{n}.moving is yes"] if False else []]
    if s["called"]:
        out.append([f'{n}.text contains "{spoken(s["called"])}"'])
    if s["glow"]:
        out.append([f"{n}.glows is yes"])
    return out


def shop(u, plan, way):
    s, n = u.set, u.name
    out = []
    for i, x in enumerate(s["items"], 1):
        after = dict(speed=f"me.speed is {x['to']}", jump=f"me.jump is {x['to']}", heal="me.health rises", health=f"me.maxhealth is {x['to']}", trail="me.sparks is yes", item=f"me.{x.get('item')} rises by {x['to']}", link=f"{n}.times rises")[x["does"]]
        rows = [f'{n}{i}.text contains "{spoken(x["name"])}"', f'{n}{i}.text contains "{x["price"]}"'] + ([f'{n}{i}.text contains "{x["was"]}"'] if x.get("was") else [])
        if x["price"]:
            rows += ([f"set {s['coins']} to {x['price'] - 1}"] if x["price"] > 1 else []) + [f"use {n}{i}", "wait 1", f"{n}.times < 1", *(["set health to 20"] if x["does"] == "heal" else []), f"set {s['coins']} to {x['price']}"]
        rows += [f"use {n}{i}", after] + ([f"me.{s['coins']} is 0"] if x["price"] and x.get("item") != s["coins"] else [])
        out.append(rows)
    return out


def machine(u, plan, way):
    s, n = u.set, u.name
    out = [[f"wait {s['every'] * 3 + 2:g}", f"me.{s['gives']} > 0"]] if s["auto"] else [[f"me.{s['gives']} is 0", *way, f"me.{s['gives']} rises by at least {s['worth']}"], [f"wait {s['every'] * 2 + 2:g}", f"me.{n}Bank > 0", f"me.{s['gives']} is 0"]]
    out[0].append(f"{n}.moving is yes")
    if s["upgrades"]:
        if s["better"] == "speed" and not s["auto"]:
            out.append([f"set {s['gives']} to {s['price']}", f"use {n}Upgrade", f"me.{n}Level is 1", f"set {n}Bank to 0", f"wait {s['every'] * 10:g}", f"me.{n}Bank >= {s['worth'] * 12}"])
        out.append([f"use {n}Upgrade", f"me.{n}Level < 1", f"set {s['gives']} to {s['price']}", "wait 0.6", f"use {n}Upgrade", f"me.{n}Level is 1", f"me.{s['gives']} < {s['worth'] * 2 + 1 if s['auto'] else 1}"])
    return out


def leaderboard(u, plan, way):
    s, n = u.set, u.name
    first = s["shows"][0]
    out = [[f'{n}.text contains "{spoken(s["title"])}"', f"set {first} to 37", f'{n}.text contains "Player1: 37"', f"me.Board{first} is 37"]]
    many = s["top"] + 1
    best, worst = (f"Friend{many}", "Friend1:") if not s["low"] else ("Friend1", f"Friend{many}:")
    out.append([f"friends {many} with {first}", *([f"set {first} to 5"] if not s["low"] else [f"set {first} to 9999"]), f'{n}.text contains "1. {best}"', f'{n}.text contains "{s["top"]}. "', f'{n}.text is not "{s["top"] + 1}. "'])
    for name in s["shows"][1:]:
        out.append([f"set {name} to 12", f"me.Board{name} is 12"])
    return out


def quest(u, plan, way):
    s, n = u.set, u.name
    if not way:
        return []
    out = [[*(["wait 1"] if s["begins"] == "once" else []), *way, f'{n}.text contains "{spoken(s["done"])}"', f"me.{n}Has is {s['target']}"]]
    if s["again"]:
        out[0] = [*(["wait 1"] if s["begins"] == "once" else []), *way, f"{u.home}.times > 0"]
    if s["begins"] == "signal":
        first = next((moment(plan.use(a), e, plan) for a, e, b, _ in plan.links if b == n), None)
        return [[f"{n}.gone is yes", *first, f"{n}.there is yes", *way, f'{n}.text contains "{spoken(s["done"])}"']] if first else []
    if s["again"]:
        out.append([*way, "wait 2.5", f"me.{n}Has is 0", *([f"set {s['counts']} to {s['target'] * 2}"] if s["counts"] else way), f"{u.home}.times is 2"])
    if s["counts"] and s["target"] > 1:
        out.append([f'{n}.text contains "{spoken(s["text"])}"', f"set {s['counts']} to {s['target'] - 1}", f'{n}.text contains "{s["target"] - 1}/{s["target"]}"', f"{u.home}.times < 1", *([f"{n}Fill.width rises"] if False else []), *way, f"{u.home}.times is 1"])
    if s["bar"]:
        out.append([*way, f"{n}Fill.size rises"])
    return out


def display(u, plan, way):
    s, n = u.set, u.name
    if s["begins"] == "signal":
        return []
    out = []
    if s["shows"] == "health":
        look = {"bar": f"{n}Fill.width falls", "words": f"{n}.number falls", "hearts": f"{n}.text changes"}[s["style"]]
        out.append([f"{n}.there is yes", "wait 1", "set health to 40", look])
        if s["below"]:
            thing = n + "Fill" if s["style"] == "bar" else n
            low = max(1, s["below"] - 5)
            out.append(["wait 1", f"set health to {min(95, s['below'] + 15)}", "wait 1", f"{thing}.color is not red" if s["color"] not in ("red", "pink", "orange", "magenta") else f"{thing}.color stays", f"set health to {low}", f"{thing}.color becomes red" if s["color"] not in ("red",) else f"{thing}.color changes"])
        if s["warns"]:
            thing, mid = n + "Fill" if s["style"] == "bar" else n, max(s["below"] + 2, s["warns"] - 4)
            out.append(["wait 1", f"{thing}.color is not yellow", f"set health to {mid}", "wait 1", f"{thing}.color is yellow", "set health to 100", "wait 1", f"{thing}.color is not yellow"])
    elif s["shows"] == "number":
        out.append([f"set {s['number']} to 7", f"{n}.number is 7"])
        if s["pops"]:
            out.append(["wait 1", f"set {s['number']} to 8", f"{n}.size changes"])
    elif s["shows"] == "text":
        out.append([f'{n}.text contains "{spoken(s["text"])}"'])
    elif s["shows"] == "players":
        out.append([f"{n}.number is 1", "friends 2", f"{n}.number is 3"])
    else:
        out.append(["hold W", f"{n}.number > 10"])
    if s["fades"]:
        out.append([f"{n}.there is yes", f"wait {max(0, s['fades'] - 3)}", f"{n}.there is yes", f"{n}.gone is yes within {8:g}"])
    if "color" in u.given and s["shows"] != "health":
        out.append([*(way or [f"{n}.there is yes"]), f"{n}.color is {s['color']}"])
    return out


def menu(u, plan, way):
    s, n = u.set, u.name
    out = [[f'{n}.text contains "{spoken(s["text"])}"', f"{n}Panel.gone is yes", f"use {n}", f"{n}Panel.there is yes", "use Close", f"{n}Panel.gone is yes", f"press {s['key']}", f"{n}Panel.there is yes"]]
    for i, x in enumerate(s["entries"], 1):
        if x["does"] == "page":
            out.append([f"use {n}", f"use Entry{i}", f'Page.text contains "{spoken(x["says"])}"'])
        elif x["does"] == "bag" and (kept := numbers(plan)):
            out.append([f"set {kept[0]} to 4", f"use {n}", f"use Entry{i}", f'Page.text contains "{kept[0]}: 4"'])
        elif x["does"] in ("music", "sounds"):
            loud = next((v for v in plan.uses if (v.kind == "sounds") if (v["kind"] == "music") == (x["does"] == "music")), None)
            quiet = next((v for v in plan.uses if v.kind == "sounds" and v is not loud and (v["kind"] == "music") != (x["does"] == "music")), None)
            out.append([*([f"wait {loud['fade'] + 1:g}", f"{loud.name}.volume > 0"] if loud and loud["where"] == "everywhere" else []), f"use {n}", f"use Entry{i}", 'Page.text contains "off"', *([f"{loud.name}.volume is 0"] if loud else []), *([f"{quiet.name}.volume > 0"] if quiet and quiet["where"] == "everywhere" else [])])
    return out


def teams(u, plan, way):
    s = u.set
    if s["choose"] == "auto":
        return [[f"me.team is {s['teams'][0]}", f"friends 1", f"Friend1.team is {s['teams'][1]}" if False else f"me.team is {s['teams'][0]}", "respawn", f"{s['teams'][0]}Pad.distance < 9"]]
    return [[x for t in s["teams"] for x in (f"touch {t}Pad", f"me.team is {t}")], [f"touch {s['teams'][-1]}Pad", "leave", "respawn", f"{s['teams'][-1]}Pad.distance < 9"]]


def sky(u, plan, way):
    s = u.set
    if s["begins"] == "signal":
        return []
    out = []
    if s["minutes"]:
        a_minute = 24 / s["minutes"]            # hours of the sky in one of ours
        wait = min(3600, max(2, round(60 * 6 / a_minute)))
        hours = wait / 60 * a_minute
        out.append(["set sky.time to 12", f"wait {wait}", f"sky.time > {12 + hours * .85:g}", f"sky.time < {12 + hours * 1.15 + .1:g}"])
        out.append(["set sky.time to 12", f"wait {max(4, round(s['minutes'] * 60 * .4))}", "sky.dark is yes"])
    elif s["hour"] != 12:
        out.append([f"sky.time is {s['hour'] % 24}"])
    if s["fog"]:
        out.append([f"sky.fog is {s['fog']}"])
    if s["tint"] != "none":
        out.append([f"{u.name}Tint.tint is {s['tint']}"])
    if s["moon"] != 11:
        out.append([f"{u.name}Moon.moon is {s['moon']}"])
    return out


def weather(u, plan, way):
    s, n = u.set, u.name
    full = s["strength"] * 40
    if s["begins"] == "signal":
        return []
    out = [[f"{n}.sparks is yes", *([f"{n}.rate < {full * .3 + 5:g}", f"wait {s['builds'] * .5:g}", f"{n}.rate > {full * .3:g}", f"{n}.rate < {full * .8:g}", f"wait {s['builds'] * .5 + 2:g}"] if s["builds"] >= 4 else []), f"{n}.rate is {full}", f"{n}Cloud.y > 20"]]
    if s["faster"] > 1:
        out.append([f"{n}.speed > {dict(rain=60, snow=9, leaves=7, sand=26)[s['kind']] * (1 + (s['faster'] - 1) * .8):g}"])
    if s["lasts"]:
        out.append([f"wait {s['builds'] + s['lasts'] + 2}", f"{n}.there is no" if False else f"{n}.sparks is no within 5"])
    house = next((x for x in plan.uses if x.kind == "prop" and x["what"] in ("house", "cave")), None)
    if house:
        out.append([f"{n}.sparks is yes", f"stand on {house.name}", f"{n}.dimmed is 1", "leave", f"{n}.dimmed is 0"])
    return out


def sounds(u, plan, way):
    s, n = u.set, u.name
    if s["begins"] == "signal" or s["kind"] == "music":
        return []
    loud = f"{n}.volume > {s['volume'] * .8:g} within {s['fade'] + 4:g}"
    if s["where"] == "everywhere":
        return [[f"{n}.playing is yes", loud]]
    if s["where"] == "place":
        return [["leave", f"{n}.volume is 0 within {s['fade'] + 4:g}", f"go near Spot {s['width'] * .5:g}", f"{n}.playing is yes", loud, "leave", f"{n}.volume is 0 within {s['fade'] + 4:g}"]]
    return [["wait 1", f"{n}.volume is 0", f"fall {s['width'] + 260:g}", f"{n}.playing becomes yes"]]


def sign(u, plan, way):
    return [[f'{u.name}.text contains "{spoken(line)}"' for line in u["text"].split("\n") if spoken(line)]]


def prop(u, plan, way):
    s, n = u.set, u.name
    what = s["what"]
    if s["begins"] == "signal":
        return []                               # the link that builds it shows both
    out = [[f"{n}.there is yes", f"{n}.height > {dict(path=.05, ring=.1, pond=.2, butterfly=.02).get(what, 1.5) * (u['size'] or 1) * .7:g}"]]
    if what in ("bench", "sofa"):
        out.append([f"use {n}", "me.sitting is yes"])
    if what in ("flag", "windmill", "butterfly"):
        out.append([f"{n}.{'moving' if what == 'butterfly' else 'turning'} is yes"])
    if what in ("lamp", "campfire"):
        out.append([f"{n}.glows is yes"])
    if what == "campfire" or what in ("waterfall", "fountain"):
        out.append([f"{n}.sparks is yes"])
    if what == "waterfall":
        out.append(["Water.solid is no"])
    if what == "ladder":
        out.append([f"climb {n}", "me.y rises by at least 8"])
        out.append([f"climb {n} behind", "me.y rises by at least 8"])
    if what == "ramp":
        out.append(["Slope.friction < 0.05", "climb Ladder", "me.y rises by at least 8"])
    if what == "bridge":
        out.append(["stand on Deck 2", "me.y > 2.5"])
    if what in ("house", "cave"):
        out.append(["stand on Room 1", "Room.distance < 9"])
    return [x if x[0].startswith(n) and "there" in x[0] else [f"{n}.there is yes", *x] for x in out]


def vehicle(u, plan, way):
    n = u.name if u["count"] == 1 else u.name + "1"
    out = [[f"use {n}", "me.sitting is yes", "hold W", "wait 1.5", f"{n}.velocity > {min(u['speed'] * .5, 60):g}", "release W"], [f"use {n}", "hold W", "wait 1", "hold D", f"{n}.turning is yes"]]
    return out


def ability(u, plan, way):
    s = u.set
    if s["what"] == "doublejump":
        return [["jump twice", f"me.y rises by at least {8.2 if s['power'] >= 30 else 7.6:g}"]] + ([["jump twice", f"wait {.4 + s['floats'] * .5:g}", "me.velocity < 25", "me.velocity > 2"]] if s["floats"] else [])
    if s["what"] == "sprint":
        rows = [["me.speed is 16", f"hold {s['key']}", f"me.speed is {s['power']}", f"release {s['key']}", "me.speed is 16"]]
        if s["stamina"]:
            rows.append(["wait 1", f"hold {s['key']}", f"{u.name}.width falls", f"wait {s['stamina'] + 1}", "me.speed is 16"])
        return rows
    if s["what"] == "glide":
        return [["fall 250", "hold Space", "wait 1", f"me.velocity < {s['power'] + 6:g}", f"me.velocity > {s['power'] * .5:g}"]]
    if s["what"] == "dash":
        return [[f"press {s['key']}", f"me.velocity rises by at least {s['power'] * .4:g}"]]
    if s["what"] == "crouch":
        return [[f"hold {s['key']}", "me.speed is 8", f"release {s['key']}", "me.speed is 16"]]
    return [["fall 3", "wait 1", f"{u.home}.times < 1", *way, f"{u.home}.times rises within 5"]]


def respawn(u, plan, way):
    s, n = u.set, u.name
    out = [["die", f"wait {max(0, s['seconds'] - 1.2):g}", "me.dead is yes", "wait 1.6", "me.dead is no within 0.2"]] if s["seconds"] != 5 else []
    if s["shows"]:
        out.append(["die", f'{n}.text contains "{spoken(s["text"])}"', f"{n}.number <= {s['seconds']}", f"{n}.there is yes", f"{n}.gone is yes within {s['seconds'] + 4}"])
    if s["dark"]:
        out.append(["die", f"wait {max(0, s['seconds'] - 1)}", "Black.transparency falls"])
    return out


def saving(u, plan, way):
    return [["me.Ready is yes", *[f"me.{x} is 0" for x in u["keeps"]]]]


def places(u, plan):
    """That it stands where he said."""
    at = where(u)
    if not at:
        return []
    way, name, _ = at
    if way == "after":
        return []                               # an order, no distance: the row may go on in the next column
    other = next((x for x in plan.uses if x.name.casefold() == name.casefold()), None)
    if not other or "look" not in u.block.has or "look" not in other.block.has:
        return []
    def one(x, near=None):                      # the piece of it that is meant: the closest one, or the entrance
        if x.kind == "teleporter":
            return x.name + "In"
        if x.kind not in ("platforms", "checkpoint", "pickup"):
            return x.name
        spots = [i for i in range(len(x.spots))] if near else []
        return x.name + str(1 + min(spots, key=lambda i: math.dist(x.spots[i][::2], (near.spots or (near.spot,))[0][::2]), default=0))
    a, b = one(u, other), one(other, u)
    (w1, d1, h1), (w2, d2, h2) = footprint(u), footprint(other)
    reach = math.hypot(w1 + w2, d1 + d2) / 2 + (30 if way in ("behind", "before") else 8) + (h1 + h2) / 2       # behind something else that is there already
    if other.kind == "platforms" and other["count"] > 1 and other["space"]:
        return [[f"{a}.y > {other.name}1.y"]] if way in ("on", "above") else []
    unseen_ = lambda x: x.kind == "zone" and x["style"] == "hidden" or x.kind == "boost" and x["style"] in ("none", "hidden") or x.kind in ("effect", "spawner") or x["begins"] == "signal" and x.kind in ("enemy", "pickup", "prop")
    if unseen_(u) and unseen_(other):
        return []
    rows = [f"{x}.there is yes" for x, y in ((a, u), (b, other)) if not unseen_(y)] + ([] if plan.game and way in ("behind", "before") else [f"{a}.distance from {b} < {reach:g}"])
    if way == "behind":
        rows.append(f"{a}.z < {b}.z")
    elif way == "before":
        rows.append(f"{a}.z > {b}.z")
    elif way in ("on", "above") and not (other.kind == "prop" and other["what"] in ("house", "cave", "fence", "ring", "pond", "path")) and other.kind not in ("zone", "boost", "hazard"):
        rows.append(f"{a}.top > {b}.y")
    return [rows]


# ---- the whole small game, played from the beginning with nothing given --------------------------------------
class Walk:
    def __init__(self, plan):
        self.plan, self.have, self.steps, self.did, self.taken, self.busy, self.lit = plan, {}, [], [], {}, [], set()

    def sources(self, name):
        rank = dict(pickup=0, button=1, chest=1, zone=1, npc=2, machine=2, quest=3, enemy=4, shop=5, spawner=9)
        found = [u for u in self.plan.uses if name in (u["gives"], u["drops"]) or u.kind == "shop" and any(x.get("item") == name for x in u["items"])]
        return sorted((u for u in found if u.name not in self.busy), key=lambda u: rank.get(u.kind, 8))

    def earn(self, name, n):
        turns = 0
        while self.have.get(name, 0) < n:
            turns += 1
            found = [u for u in self.sources(name) if not (u.kind in ("chest", "quest") and u.name in self.did or u.kind == "npc" and u["once"] and u.name in self.did)]
            if not found or turns > 60:
                raise pc.Trouble(f"In this game nobody can get {n} {name}. Nothing was built.")
            for k, u in enumerate(found):       # the nearest one that works
                was = self.have.copy(), self.steps[:], self.did[:], self.taken.copy(), self.busy[:], self.lit.copy()
                try:
                    self.act(u, n - self.have.get(name, 0))
                    break
                except pc.Trouble:
                    if k == len(found) - 1:
                        raise
                    self.have, self.steps, self.did, self.taken, self.busy, self.lit = was

    def act(self, u, want=1):
        """Does it once, as a player would, and says what has to come of it."""
        s, plan = u.set, self.plan
        self.busy.append(u.name)
        first = None
        if s.get("begins") == "signal":             # first what makes it come
            first = next((plan.use(a) for a, event, b, _ in plan.links if b == u.name and event == "Did"), None)
            if first and first.name not in self.did and first.name not in self.busy:
                self.act(first)
        if s.get("needs"):
            self.earn(s["needs"], max(s["amount"], want if s.get("all") else 1))
        steps = None
        if u.kind == "pickup":
            i = self.taken.get(u.name, 0)
            self.taken[u.name] = i + 1
            if i and i % s["count"] == 0 and s["begins"] == "signal" and first and first.name not in self.busy:
                self.act(first)                 # and once more, so that there are new ones
            elif i >= s["count"] and not s["back"]:
                raise pc.Trouble(f"There is not enough of {u.name} in this game. Nothing was built.")
            steps = ([f"wait {s['back'] + 1:g}"] if i and i % s["count"] == 0 and s["begins"] == "once" else []) + [f"touch {u.name}{i % s['count'] + 1}"]
        elif u.kind == "shop":
            i = next((i for i, x in enumerate(s["items"]) if u.name + str(i) not in self.did), 0)
            x = s["items"][i]
            self.earn(s["coins"], x["price"])
            self.did.append(u.name + str(i))
            self.have[s["coins"]] = self.have.get(s["coins"], 0) - x["price"]
            if x.get("item"):
                self.have[x["item"]] = self.have.get(x["item"], 0) + x["to"]
            self.steps += [f"use {u.name}{i + 1}", dict(speed=f"me.speed is {x['to']}", jump=f"me.jump is {x['to']}", health=f"me.maxhealth is {x['to']}").get(x["does"], f"{u.name}.times rises")]
            self.finish(u)
            return
        elif u.kind == "quest" and s["counts"]:
            self.earn(s["counts"], s["target"])
            steps = []
        elif u.kind == "machine":
            level = self.have.get(u.name, 0) if s["better"] == "worth" else 0
            drops = max(1, math.ceil(want / s["worth"] / (level + 1)))
            steps = [f"wait {math.ceil(drops * s['every'] * 1.15 + 2)}"] + ([f"touch {u.name}Collector"] if not s["auto"] else [])
            self.steps += steps + [f"me.{s['gives']} >= {self.have.get(s['gives'], 0) + drops * s['worth'] * (level + 1)}"]
            self.have[s["gives"]] = self.have.get(s["gives"], 0) + drops * s["worth"] * (level + 1)
            if s["upgrades"] and u.name + "Upgrade" not in self.did and self.have[s["gives"]] >= s["price"]:
                self.did.append(u.name + "Upgrade")
                self.steps += [f"use {u.name}Upgrade", f"me.{u.name}Level is 1"]
                self.have[s["gives"]] -= s["price"]
                self.have[u.name] = 1
            self.did.append(u.name)
            self.busy.pop()
            return
        elif u.kind == "button" and u.name in self.did and s["wait"] > .4:
            steps = [f"wait {s['wait'] + .3:g}", *trigger(u, plan, bare=True)]
        elif u.kind == "teleporter" and u.name in self.did:
            steps = ["leave", "wait 1.5", *trigger(u, plan, bare=True)]
        else:
            steps = trigger(u, plan, bare=True)
        if steps is None:
            self.busy.pop()
            return
        if s.get("needs") and (s["takes"] or s.get("all")):
            spent = self.have[s["needs"]] if s.get("all") else s["amount"]
            self.have[s["needs"]] -= spent
        else:
            spent = 1
        if s.get("gives") or s.get("drops"):
            name = s.get("gives") or s["drops"]
            self.have[name] = self.have.get(name, 0) + s["worth"] * (spent if s.get("all") else 1)
        self.steps += steps
        if u.kind == "pickup" and s.get("gives"):
            pass                                # he may have walked through this one on his way to the last: what he has counts
        elif steps and "out" in u.block.has and u.kind != "respawn" and not (u.kind == "hazard" and s["damage"] >= 100):
            self.steps.append(f"{u.home}.times " + ("> 0" if u.kind in ("quest", "enemy") else "rises"))
        elif u.kind == "quest":
            self.steps.append(f'{u.name}.text contains "{spoken(s["done"])}"')
        if s.get("gives") and u.kind != "machine":
            self.steps.append(f"me.{s['gives']} >= {self.have[s['gives']]}")
        self.finish(u)

    def finish(self, u):
        self.did.append(u.name)
        self.busy.pop()
        for a, event, b, seconds in self.plan.links:
            other = self.plan.use(b)
            if a == u.name and event == "Did" and b not in self.did:
                self.steps += ([f"wait {seconds:g}"] if seconds else []) + ([] if other.kind == "enemy" or b in self.lit else effect(other))
                self.lit.add(b)
                if other.kind not in ("enemy", "quest", "timer", "npc", "pickup"):
                    self.did.append(b)

    def course(self):
        """Every jump of an obby, one after the other, with what stands on the way."""
        rows = [u for u in self.plan.uses if u.kind == "platforms" and u.spots]
        by = {u.name.casefold(): u for u in self.plan.uses}

        def follows(u):
            """The platforms or the ferry before it, also when he names something that stands on them."""
            x, n = u, 0
            while where(x) and n < 40 and (x is not u or where(x)[0] == "after"):
                x, n = by.get(where(x)[1].casefold()), n + 1
                if not x or x is u:
                    return None
                if x.kind == "platforms" and x.spots or x.kind == "mover":
                    return x
            return None

        def stands(u):
            """The platforms it stands on, whatever he hangs it onto."""
            x, n = u, 0
            while where(x) and where(x)[0] in ("on", "after", "above") and n < 40:
                x, n = by.get(where(x)[1].casefold()), n + 1
                if not x or x is u:
                    return None
                if x.kind == "platforms" and x.spots:
                    return x
            return None

        def begins(u):                          # nothing with jumps comes before it
            seen = [u]
            while (u := follows(u)) and u not in seen:
                if u.kind == "platforms":
                    return False
                seen.append(u)
            return True
        chain, after = [], {follows(u).name: u for u in self.plan.uses if u.kind in ("platforms", "mover") and follows(u)}
        for u in [x for x in rows if begins(x)] + rows:         # each one behind the one it follows
            while u and u not in chain:
                chain.append(u)
                u = after.get(u.name)
        for u in chain:
            if u.kind == "mover":
                self.steps.append(f"cross {u.name}")
                self.did.append(u.name)
                continue
            for i in range(1, u["count"] + 1):
                if u["kind"] == "blinks":       # a player waits until it comes back, and jumps then
                    period = u["back"] + gone_for(u, self.plan) + 1
                    self.steps += [f"{u.name}{i}.gone is yes within {period:g}", f"{u.name}{i}.there is yes within {period:g}"]
                self.steps.append(f"cross {u.name}{i}")
                for c in self.plan.uses:
                    if c.kind == "checkpoint" and stands(c) is u:
                        for k, spot in enumerate(c.spots, 1):
                            if math.dist(spot[::2], u.spots[i - 1][::2]) < 1:
                                self.steps += [f"{c.name}{k}.color is {c['lit']}", *(["respawn", f"{c.name}{k}.distance < 9"] if k == 1 else [])]
                        self.did.append(c.name)
            self.did.append(u.name)
        for z in self.plan.uses:
            if z.kind == "zone" and stands(z):
                self.steps.append(f"{z.name}.times > 0")
                if z["gives"]:
                    self.have[z["gives"]] = self.have.get(z["gives"], 0) + z["worth"]
                self.did.append(z.name)
                self.did += [b for a, event, b, _ in self.plan.links if a == z.name and event == "Did" and self.plan.use(b).kind != "pickup"]

    def run(self):
        plan = self.plan
        for u in plan.uses:
            if u.kind == "timer" and u["begins"] == "once":
                self.did.append(u.name)
        self.course()
        order = dict(pickup=1, button=2, npc=2, chest=3, machine=3, enemy=4, shop=5, door=5, teleporter=6, zone=8, quest=9)
        skip = {"prop", "sign", "leaderboard", "display", "sky", "weather", "sounds", "saving", "respawn", "teams", "ability", "menu", "effect", "platforms", "spawner", "pet", "tool", "mover", "hazard", "timer"}
        for u in sorted(plan.uses, key=lambda u: order.get(u.kind, 7)):
            if u.kind in skip or u.name in self.did:
                continue
            if u.kind == "pickup" and any(name == u["gives"] for name in (x["needs"] or x["counts"] or x["coins"] for x in plan.uses)):
                continue                        # taken as far as somebody needs them
            self.act(u)
        if not [x for x in self.steps if not x.startswith("wait")]:
            raise pc.Trouble("There is nothing to play from beginning to end in that. Nothing was built.")
        return self.steps


# ---- from the plan to something that was tried -------------------------------------------------------------
SURE = {"beep", "click", "boom", "roar", "growl", "splash", "fanfare", "whoosh", "slash", "squish", "hit", "boing", "horn", "wind"}


def limits(plan):
    """What a rehearsal can't show, however well it went."""
    rows = []
    for u in plan.uses:
        if u["sound"] not in (None, "none", *SURE) and not (u["sound"] == "chime" and u.kind in ("pickup", "shop", "chest")):       # a quick rising ping: a coin, no bell
            rows.append(f"whether the built-in sound of {u.name} is a {u['sound']} to his ears")
        if u.kind == "sounds" and u["kind"] not in SURE:
            rows.append(f"{u.name} plays nothing before he pastes the id of his music" if u["kind"] == "music" else f"whether the built-in sound of {u.name} is a {u['kind']} to his ears")
        if u.kind == "platforms" and u["kind"] == "slippery":
            rows.append(f"how far one slides on {u.name} in Studio")
        if u.kind == "vehicle":
            rows.append(f"how {u.name} drives with Studio's own physics")
        if u.kind == "saving":
            rows.append("saving in a published game")
        if u.kind == "sky" and u["moon"] != 11:
            rows.append("how the sky with the bigger moon looks in Studio")
    return tuple(dict.fromkeys(rows))


def demands(plan):
    rows = []
    for u in plan.uses:
        for steps in checks(u, plan) + places(u, plan):
            rows.append((u.quote or u.name, f"{u.name}: {tell(u, plan)}", steps, u.kind == "sign" or u.kind == "display" and len(steps) < 3 and not re.match(r"set|hold|friends|wait|touch|use|leave", steps[0]) or u.kind == "prop" and u["begins"] == "once" or u.kind == "respawn" and steps[-1].startswith("me.dead")))
    for a, event, b, seconds in plan.links:
        first, target = moment(plan.use(a), event, plan), plan.use(b)
        if first is not None:
            rows.append((target.quote or b, f"{a} sets off {b}", [*before(target), *first, *([f"wait {seconds:g}"] if seconds else []), *effect(target)], False))
    out = []
    for quote, want, steps, still in rows:
        d, wrong = w.demand(quote, want, steps)
        if wrong:
            raise AssertionError(f"{want}: {wrong}")          # our own check, not a plan of the model
        out.append(replace(d, still=still))
    return tuple(out)


def wished(plan):
    return w.Wish(plan.text, plan.name, said(plan), plan.cannot, demands(plan), plan.left, limits=limits(plan))


def said(plan):
    """One line for the card, by us: only what is really in it."""
    rows = [f"{u.name}, {tell(u, plan)}" for u in plan.uses]
    text = "; ".join(rows)
    return text if len(text) < 700 else "; ".join(f"{u.name}, a {u.kind}" for u in plan.uses)


def assembled(plan, others=(), origin=(0, 0, 0), old=None):
    """The plan as instances, every block played with its settings, and in a game the whole way through."""
    plan, reach = laid(plan, old)
    plan = replace(plan, key=plan.key or uuid.uuid4().hex)
    wish, parts = wished(plan), compiled(plan)
    r = w.Rehearsal(wish, parts, others, origin, ours=True)
    tree, wrong = r.tree()
    if not tree:
        return w.Made(wish, parts, (), tuple("it could not be built" for _ in wish.demands), tuple(wrong), origin=origin, plan=plan)
    tree = kept(plan, tree)
    verdicts, faults = r.played(tree)
    made = w.Made(wish, parts, tree, verdicts, tuple(wrong) + faults, origin=origin, plan=plan, reach=reach)
    if plan.game and not any(verdicts) and not made.faults:
        try:
            steps = Walk(plan).run()
        except pc.Trouble as e:
            return replace(made, faults=made.faults + (str(e),))
        d, bad = w.demand(plan.text, "the whole game from the beginning, with nothing given", steps)
        if bad:
            raise AssertionError(bad)
        way = replace(wish, demands=(d,))
        verdict, more = w.Rehearsal(way, parts, others, origin, ours=True).played(tree)
        made = replace(made, wish=replace(wish, demands=(*wish.demands, d)), verdicts=(*verdicts, *verdict), faults=made.faults + more)
    return made


def kept(plan, tree):
    """The save module is the fixed one of studioprogress.luau, with the names of his numbers. No model gets to see or change it."""
    keep = next((u for u in plan.uses if u.kind == "saving"), None)
    if not keep:
        return tree
    module = w.source("studioprogress")
    first = next(x for x in module.splitlines() if x.startswith("local defaults"))
    module = module.replace(first, "local defaults = " + lua({x: 0 for x in keep["keeps"]}), 1)
    start = next(x for x in tree if x["op"] == "new" and x["name"] == keep.name and x["class"] == "Script")
    return (*tree, dict(op="new", id=len([x for x in tree if x["op"] == "new"]) + 1, up=start["up"], name="Profiles", props={}, attrs=dict(Namespace=plan.key), tags=[], source=module, **{"class": "ModuleScript"}))


# ---- the conversation with the model --------------------------------------------------------------------------
def missing(plan, reply):
    """What the comparison found, in his own words. Reasons and feelings are no parts of a game."""
    rows = []
    text = " ".join(w.words(plan.text))
    for m in re.finditer(r'(?m)^\W*MISSING\s*["“](.+?)["”]\s*\|?\s*(.*)', reply):
        said_ = w.words(m[1])
        if not said_ or w.PURPOSE.match(m[1]) or sum(x in text for x in said_) < len(said_) * .7:
            continue
        rows.append((m[1].strip(), m[2].strip()[:160]))
    return rows


PROOF = '''A Roblox maker said: "{wish}"
This is what will be built. Every line really happens:
{told}

Is this fulfilled by a line, in the sense he means it? Other words for the same count. What a thing is called proves nothing: the line has to say that it happens.
{asked}
Answer nothing but one line for each number, with the line that does it and the words copied from it, or NO if none does. Like
1. L2 "opens for 5 seconds"
or
1. NO'''


def proven(ask, plan, quotes, strict=False):
    """Which of his words are there after all. Counts only with the words of the build that do it.
    strict: the model has said itself that no block does it, so half of what he names has to be in that line too."""
    lines = told(replace(plan, code=())).splitlines()
    reply = ask(PROOF.format(wish=plan.text, told="\n".join(f"L{i} {x[2:]}" for i, x in enumerate(lines, 1)), asked="\n".join(f'{i}. "{q}"' for i, q in enumerate(quotes, 1))))
    found = set()
    seen = set()
    for m in re.finditer(r"(?m)^\W*(\d+)[.):]\s*\W*(?:L(\d+)\b\W*[\"“](.+?)[\"”]?\s*$|(NO)\b)", reply):
        i = int(m[1]) - 1
        if not 0 <= i < len(quotes) or i in seen:
            continue
        seen.add(i)
        if m[4] or not 0 < int(m[2]) <= len(lines):
            continue
        line = lines[int(m[2]) - 1]
        for u in plan.uses:
            line = re.sub(rf"\b{u.name}\b", "", line)
        if sum(x in line.casefold() for x in w.words(m[3])) < max(1, len(w.words(m[3])) * .6):
            continue
        named = w.uncovered(quotes[i], ())
        if strict and len(w.uncovered(quotes[i], (w.Demand(line, "", (), ()),))) > len(named) / 2:
            continue
        found.add(quotes[i])
    return found


def unseen(plan):
    """Words of his that stand nowhere in what will be built. A hint for the comparison, no verdict."""
    have = set(w.words(told(plan) + " " + " ".join(q + " " + x for q, x in plan.cannot)))
    text = w.uncovered(plan.text, (w.Demand(" ".join(have), "", (), ()),))
    return tuple(text)


THINGS = [("door|gate", "door"), ("shop|store|vending machine", "shop button npc"), ("shopkeeper|npc|villager|guide|wizard|merchant|blacksmith", "npc"), ("enem(?:y|ies)|zombies?|monsters?|boss|slimes?|ghosts?|guards?|spiders?", "enemy"), ("checkpoints?", "checkpoint"), ("coins?|gems?|crystals?", "pickup display machine quest shop button chest"),
          ("lava", "hazard"), ("pets?", "pet"), ("cars?|karts?|trucks?", "vehicle"), ("elevator", "mover"), ("teleporters?|portals?", "teleporter"), ("trampolines?|jump ?pads?", "bouncer"), ("leaderboard|scoreboard", "leaderboard"), ("obby|parkour|platforms?", "platforms mover"), ("sword|axe|wand", "tool"),
          ("chests?", "chest"), ("bridge", "platforms prop"), ("potions?|elixir", "pickup shop tool chest button"), ("waterfall|cave|tower|windmill|campfire|ladder|fence|statue|fountain|bench|trees?|mushrooms?|walls?|ramps?|slides?", "button bouncer pickup"), ("roof|house", ""), ("fish", ""), ("tag|tagged|tagging", ""), ("(?:rotating|spinning|turning) platforms?", ""), ("pickaxe|drill|conveyor(?: belt)?", "tool machine"), ("gap|pit|cliff", "platforms"), ("signs?|board", "sign leaderboard")]


def absent(plan):
    """Things he names that stand nowhere, also when they are only what the rest belongs to: the door for the sign at the door."""
    text = core(plan.text)
    kinds, every, out = {u.kind for u in plan.uses}, "|".join(x for x, _ in THINGS), []
    built = told(plan).casefold()
    for rule, fits in THINGS:
        m = re.search(rf"(?i)\b({rule})\b(?! (?:\w+ )?(?:{every})\b)", text)
        if m and not kinds & set(fits.split()) and not re.search(rf"\b(?:{rule})\b", built) and not any(re.search(rf"\b(?:{rule})\b", f"{q} {why}".casefold()) for q, why in plan.cannot):
            out.append((m[1], f"no {m[1]} stands there. Make it too, so that the rest has its place" + (": a prop house, and the other thing next to it" if m[1].casefold() in ("roof", "wall") else "")))
    return out


def compared(ask, plan):
    gone = unseen(plan)
    hint = f"(Not there word for word: {', '.join(gone)}. Often another word says the same.)\n" if gone else ""
    named = lambda u: re.sub(r'"[^"]*"', "", re.sub(r"\b" + u.name + r"\b", "", tell(u, plan))).casefold()
    odd = [(u.name, x) for u in plan.uses if u.kind not in ("shop", "sign", "npc") for x in re.findall(r"[A-Z]?[a-z]{3,}", u.name) if x.casefold().rstrip("s") in plan.text.casefold() and x.casefold().rstrip("s")[:6] not in named(u) and x.casefold() not in w.SOFT] or [(u.name, x) for u in plan.uses if u.kind in ("spawner", "prop", "effect", "npc", "display", "zone") for x in re.findall(r"[A-Z]?[a-z]+", u.name)
           if any(re.fullmatch(rf"(?i)(?:{rule})", x) and u.kind not in fits.split() for rule, fits in THINGS) and x.casefold().rstrip("s") not in tell(u, plan).casefold()]
    hint += "".join(f"({name} is only called so: no {x} is in that line.)\n" for name, x in odd)
    gone = missing(plan, ask(AUDIT.format(wish=plan.text, told=told(plan), hints=hint)))
    if not gone:
        return gone
    there = proven(ask, plan, [q for q, _ in gone])
    return [(q, why) for q, why in gone if q not in there]


def planned(ask, text, outline="", game=False):
    """His sentence as a plan of blocks. The first answer that can be read is mended into one that plays; what is missing goes back once,
    and what is missing after that is said to him, not hidden. Gives the plan and how many questions it took."""
    question, asked, real = prompt(text, w.place(outline), game), 0, ask

    def ask(words_):
        nonlocal asked
        asked += 1
        return real(words_)
    answer = ask(question)
    plan, wrong = understood(text, answer, game)
    if not plan:
        answer = ask(question + "\nOnly the JSON object, no other word.")
        plan, wrong = understood(text, answer, game)
        if not plan:
            return None, asked
    if not plan.uses:                           # new code fails far more often than a block that comes close
        answer = ask(question + FIX.format(answer=answer, faults="- no block is in it. New code often fails. Take the blocks that come closest and set them; new code only for what is left then"))
        plan = understood(text, answer, game)[0] or plan
        if not plan.uses:
            return plan, asked

    def gaps(p):
        p = replace(p, code=tuple(x for x in p.code if not re.search(r"(?i)no (?:new |extra )?code is needed|already does|is already", x[1])))
        his = lambda q: not w.PURPOSE.match(q) and sum(x in w.words(text) for x in w.words(q)) >= len(w.words(q)) * .7
        p = replace(p, code=tuple(x for x in p.code if his(x[0]) or not p.uses))       # its own ideas, not his
        if p.uses and p.cannot:                 # "not possible, the closest is this counter": then the counter may do it
            there = proven(ask, p, [q for q, _ in p.cannot])
            p = replace(p, cannot=tuple(x for x in p.cannot if x[0] not in there))
        if p.uses and p.code:                   # models like to order code for what a block does already
            there = proven(ask, p, [q for q, _ in p.code], strict=not p.game)
            p = replace(p, code=tuple(x for x in p.code if x[0] not in there))
        rest = []
        if p.game:                              # code beside a whole game breaks more than it brings: he hears what is not in it
            rest = [(q, "no block that is chosen does it") for q, _ in p.code]
            p = replace(p, code=())
        gone = compared(ask, p)
        gone += [x for x in rest if not any(x[0] in q or q in x[0] for q, _ in gone)]
        return p, gone + [x for x in holes(p) + absent(p) if not any(x[0] in q for q, _ in gone)]
    plan, gone = gaps(plan)
    if gone:
        faults = [f'he said "{q}", but {why or "it is not in it"}. Use a setting or another block for it, new code only if nothing fits' for q, why in gone] + (["use no code, only blocks"] if game else []) + wrong[:5]
        new, _ = understood(text, ask(question + FIX.format(answer=answer, faults="\n".join("- " + x for x in faults))), game)
        if new and new.uses:
            new, left = gaps(new)
            if len(left) < len(gone) or len(left) == len(gone) and len(new.code) < len(plan.code):
                plan, gone = new, left
    return replace(plan, left=tuple(q for q, _ in gone)), asked


def hooks(plan):
    """How new code finds the blocks beside it."""
    rows = [f"  {u.name}: {tell(u, plan)}" for u in plan.uses]
    rows.append(f'  In scripts: local parts = workspace:WaitForChild("{plan.name}"). ' + " ".join(
        [f"parts.{u.home}.Did.Event:Connect(function(player) ... end) runs when {happening(u)}." for u in plan.uses if "out" in u.block.has] + [f"parts.{u.home}.Go:Fire(player) sets off {u.name}." for u in plan.uses if "in" in u.block.has]))
    if numbers(plan):
        rows.append(f'  {", ".join(numbers(plan))}: numbers of each player, player:GetAttribute("{numbers(plan)[0]}") and player:SetAttribute on the server. No leaderstats for them.')
    return "\n".join(rows)


def joined(one, two):
    """Two builds as one list of instances, for one undo step."""
    shift = max([x["id"] for x in one if x["op"] == "new"] + [0])

    def moved(v):
        if isinstance(v, (list, tuple)) and v and v[0] == "R" and isinstance(v[1], int):
            return ["R", v[1] + shift]
        return v
    return (*one, *(x | dict(id=x["id"] + shift, up=x["up"] + shift if isinstance(x["up"], int) else x["up"], props={k: moved(v) for k, v in x["props"].items()}) if x["op"] == "new" else x for x in two))


def lighter(made):
    """A game that fails at something he never asked for, without that. None: everything that fails is his."""
    plan, bad = made.plan, {name for d, v in zip(made.wish.demands, made.verdicts) if v for name in re.match(r"(\w+)(?: sets off (\w+))?", re.sub(r"\.\w+ sets", " sets", d.want)).groups() if name}
    lost = lambda p: {*unseen(p), *(q for q, _ in holes(p) + absent(p))}
    for u in plan.uses:
        if u.name not in bad or any(x.casefold().rstrip("s") in plan.text.casefold() for x in re.findall(r"[A-Z]?[a-z]{3,}", u.name)):
            continue                            # what he named himself is never left out quietly
        rest = mended(replace(plan, uses=tuple(replace(x, at="" if where(x) and where(x)[1].casefold() == u.name.casefold() else x.at, spots=(), exit=(0, 0, 0)) for x in plan.uses if x is not u), links=tuple(x for x in plan.links if u.name not in (x[0], x[2]))))
        if rest.uses and lost(rest) <= lost(plan) and u.name not in [x.name for x in rest.uses]:
            return rest
    return None


def completed(ask, plan, outline="", others=(), origin=(0, 0, 0), taken=()):
    """The blocks, and after them the new code for what no block does, under the same strict checks as ever."""
    made = assembled(plan, others, origin) if plan.uses else None
    for _ in range(3):
        less = plan.game and made and any(made.verdicts) and lighter(made)
        if not less:
            break
        gone = tuple(q for q, _ in compared(ask, less) + holes(less) + absent(less))       # he hears of it if it was his after all
        plan, made = replace(less, left=tuple(dict.fromkeys(less.left + gone))), None
        made = assembled(plan, others, origin)
    if not plan.code or made and not made.tree:
        return made
    words_ = " ".join(q for q, _ in plan.code)
    text = "; ".join(f"{q} ({want})" for q, want in plan.code)
    wish, asked = w.listen(ask, text if made else plan.text, "\n".join(x for x in (outline, hooks(made.plan) if made else "") if x))
    names = {plan.name.casefold(), *(x.casefold() for x in taken)}
    first, n = wish.name, 2
    while wish.name.casefold() in names:
        wish, n = replace(wish, name=f"{first} {n}"), n + 1
    if not wish.demands:
        return made and replace(made, wish=replace(made.wish, left=made.wish.left + (words_,)))
    wish = replace(wish, left=tuple(x for x in wish.left if x in w.words(plan.text)))
    new = w.write(ask, wish, "\n".join(x for x in (outline, hooks(made.plan) if made else "") if x), (*others, *([made.tree] if made else ())), origin)
    new = replace(new, asked=new.asked + asked)
    if not made:
        return new
    if not new.tree:
        return replace(made, wish=replace(made.wish, left=made.wish.left + (words_,)), asked=made.asked + new.asked)
    return with_code(replace(made, asked=made.asked + new.asked), new)


def with_code(made, new):
    """Blocks and new code as one build. The new code is known as such, so that he hears which part it is."""
    both = replace(made.wish, demands=made.wish.demands + new.wish.demands, left=made.wish.left + new.wish.left, limits=tuple(dict.fromkeys((*made.wish.untried, *new.wish.untried))), cannot=made.wish.cannot + new.wish.cannot)
    return replace(made, wish=both, tree=joined(made.tree, new.tree), verdicts=made.verdicts + new.verdicts, faults=made.faults + new.faults, code=new)


def report(made, live=None):
    """What stands in his place now, in short. Finished blocks, new code, and what is not in it are told apart."""
    plan, live = made.plan, live or []
    blocks_ = made.verdicts[:len(made.verdicts) - (len(made.code.verdicts) if made.code else 0)]
    seen, wrong = sum(1 for v in live if v == ""), [d.want.split(":")[0] for d, v, x in zip(made.wish.demands, made.verdicts, [*live, *[None] * len(made.verdicts)]) if v or x]
    rows = [f"{plan.name} is in the place."]
    if wrong:
        rows.append("Not right yet: " + w.join(list(dict.fromkeys(wrong))[:4]) + ".")
    elif made.done:
        rows.append("All of it works" + (", played through from start to end" if plan.game else "") + f" in a rehearsal on this PC, {len(made.verdicts)} checks" + (f", {seen} of them in Studio's Play too." if seen else ", not in Studio yet: press Play to see it."))
    else:
        rows.append(f"What is there works in a rehearsal on this PC, {sum(1 for v in blocks_ if not v)} checks.")
    if made.code:
        fine = not any(made.code.verdicts) and not made.code.faults
        rows.append(f"New code, no finished block: {w.join([x.quote for x in made.code.wish.demands][:3])}. " + ("It passed its checks once, so try it." if fine else "It does not work yet."))
    if made.faults:
        rows.append("Also wrong: " + w.join(list(made.faults[:2])) + ".")
    if made.wish.left:
        rows.append("Not in it: " + ", ".join(f'"{x}"' for x in dict.fromkeys(made.wish.left)) + ".")
    if made.wish.missing:
        rows.append("Not possible here: " + w.join([f'"{q}" ({why.rstrip(".")})' for q, why in made.wish.missing]) + ".")
    if made.wish.untried:
        rows.append("Not tried: " + w.join(list(made.wish.untried)[:4]) + ".")
    rows.append("The scripts are yours, in ServerScriptService, with their settings at the top.")
    return " ".join(rows)
