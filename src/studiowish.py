"""Any small game part from one sentence. His words become a list of demands, a model writes one build for them, and the build is
rehearsed on this PC (studioworld.luau) before it goes into the place as one undo step. The judge is code: it plays the list.
A model never decides that something is done, and nothing it writes runs in Studio outside of a play test."""
import functools
import json
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import pc

COLORS = "red orange yellow gold brown green lime teal cyan turquoise blue purple violet pink magenta white black grey gray silver beige tan".split()
YES = dict(yes=True, true=True, no=False, false=False)
FLAGS = set("there gone open solid glows light sparks playing on dead sitting shaking dark locked".split())
FACTS = FLAGS | set("count x y z top bottom height width depth size turn moving distance color material transparency text number health speed parts gap value times weight tint moon dimmed sees".split())
MEASURED = set("rate pitch volume brightness range fontsize friction velocity".split())
FACTS.update(MEASURED)
COUNTED = MEASURED | set("count x y z top bottom height width depth size distance transparency number health speed parts gap maxhealth jump deaths facing times weight moon dimmed".split())
OWN = dict(sky={"time", "dark", "fog", "brightness"}, camera={"shaking", "fov", "locked"}, screen={"text", "number"}, sound={"playing"})
KEYS = {"space": "Space", "shift": "LeftShift", "leftshift": "LeftShift", "ctrl": "LeftControl", "control": "LeftControl", "leftcontrol": "LeftControl", "enter": "Return", "return": "Return", "tab": "Tab", "click": "MouseButton1", "mouse": "MouseButton1",
        "leftclick": "MouseButton1", "mousebutton1": "MouseButton1", "rightclick": "MouseButton2", "up": "Up", "down": "Down", "left": "Left", "right": "Right", "escape": "Escape", "backspace": "Backspace"} | {str(i): n for i, n in enumerate("Zero One Two Three Four Five Six Seven Eight Nine".split())}
SMALL = dict(zero=0, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, fifteen=15, twenty=20, thirty=30, forty=40, fifty=50, sixty=60, ninety=90, hundred=100)

GRAMMAR = '''STEPS, what the player does:
  touch X (goes there and runs into it or lands on it) · stand on X 3 (three seconds) · walk to X · walk 20 (just walks on for 20 studs, towards nothing) · leave (far away from everything) · go near X 10 (stands 10 studs from it) · look at X
  use X (its prompt, click, screen button or seat, whichever it has) · type "Rex" in X · equip X · unequip (puts the tool away) · swing (uses the tool he holds) · attack X (with his tool)
  press E · hold LeftShift · release LeftShift · hold W · jump · jump twice (the second time in the air) · drop on X 15 (falls on it from 15 studs up) · fall 30 (from 30 studs up) · die · respawn (die and come back) · wait 5
  attack Boss 6 times (any step can be repeated like this)
  set Coins to 50 (only for a number that the game keeps for the player and that matters here) · set sky.time to 23.5 · set health to 20
CHECKS, what is seen. X is the name you give to a thing, one word like Coin or ShopSign. Several of a kind are Coin1, Coin2, and Coin means all of them (after "touch Coin" the one he touched). count counts things, not lines on a board.
  X.there is yes · X.gone is yes · X.count >= 2 · X.color is red · X.material is lava · X.text contains "Shop" · X.number is 30 (the first number written on it) · X.solid is no · X.glows is yes · X.sparks becomes yes (particles, fire, smoke)
  X.open is yes (he can get through) · X.moving is yes · X.turning is yes · X.size, X.height, X.width, X.transparency, X.health · X.distance falls (it comes closer to the player) · X.playing becomes yes (a sound in it)
  X.rate (particle count per second) · X.speed (Humanoid WalkSpeed or particle Speed) · X.velocity (physical speed) · X.pitch (sound PlaybackSpeed) · X.volume · X.brightness (Light) · X.range (Light) · X.fontsize (TextSize) · X.friction (CustomPhysicalProperties)
  X.distance from Y < 8 (centre to centre in studs, not from player) · me.velocity (actual speed, not WalkSpeed)
  X.y > Y.y (higher than) · X.gap grows (each gap to the next one wider) · X.height grows (each one taller than the one before) · Compare only like this, never write sums
  me.health · me.dead · me.speed · me.jump (how many studs high he can jump) · me.y (how high his feet are) · me.Coins (a number the game keeps for him, any name) · me.held (his tool) · me.tools contains "Sword" · me.sparks · me.sitting · me.team
  screen.text contains "You win" · sound.playing becomes yes · camera.shaking becomes yes · camera.fov · sky.time (0 to 24) · sky.dark
  Forms: is · is not · contains · > · < · >= · <= · becomes (at any moment since the last step) · changes · stays (the same as before the last step) · rises · falls · rises by 5 · rises by at least 20 · grows · shrinks'''

DEMANDS = '''A hobby Roblox maker says what he wants next in his game. Turn it into a short list of demands that a program can check by playing. You do not build anything yet.
{place}
What he talks about and is not in the place yet has to be made as well, small and simple, so that what he asks for can be seen working. An improvement ("the door should slide") means: make the thing, already with the improvement. Stay with what he said: no extras of your own.

Answer in exactly this form:
NAME one to three words, the name of this part of the game
SAY one short plain line to him: what he will get, with every number, colour and condition he named
NOT "his words" | why that is impossible here (leave this line out if there is nothing)
DEMAND "his own words, copied" | what has to be true, exact enough to build it from: which things, what they are called, what happens when, how long
  steps and checks, one per line

Impossible here: real money, saving between visits, music or pictures or meshes or animations from the store (built-in sound effects, and moving parts by script, are possible), a published game's data.

Usually ONE demand: a short playable example with the requested end result. Add a second only for another independent behaviour or the other side of a condition. Never more than six. Every word of his that names a thing, a property, a number, a place, an event or a condition belongs into a quote.
Do NOT invent extra gameplay. A sign saying press a key needs a text check, NOT pressing it. A coloured light needs colour AND brightness, not a new trigger. Keep actions and their outcome in one demand. Check a visible change on its own named part, not a new number invented to represent it. Do not check a diagnostic message instead of what happens.
Each demand is a new play test: the player stands on the spawn pad in the middle, 100 health (heals 1 a second), walk speed 16, jump height 7.2, everything as built.

{grammar}
Time: a check waits up to 3 seconds for it to come true; for longer write X.gone is yes within 10. "becomes", "changes", "rises" and "stays" compare with the moment before the last step that was not a wait. So: step, checks for at once, wait, checks for later.

A good check is one that every correct build passes and a build without this feature fails.
  - Check what he said, nothing he did not say: no exact counts, positions, sizes, texts or colours of your own. Things you invent must stand in the demand's text, or the builder can't know them.
  - Why he wants it ("so people know where to go", "so it feels better") is no demand of its own.
  - Both sides of a condition: with enough coins it opens, with fewer it stays shut.
  - "For 4 seconds": it is so, wait 3, still so, wait 3, over. A time he left open: choose a short one and write it into the demand's text.
  - Where he is: X.distance < 8 (after a teleport, or where he comes back after respawn).
  - Short events (a flash, a shake, a sound, a puff) need "becomes" or "changes" immediately after the trigger, without waiting. "becomes" requires a transition from a different value. Only use "stays" for NO change. A flying player is checked with rises: me.y rises by at least 15.
  - Test movement with X.moving is yes or X.turning is yes; not distance from a player who just moved. For proximity go near X 4 first. For a respawn, touch Checkpoint then respawn then Checkpoint.distance < 8.
  - No built-in map, no other players. Use local geometry and effects; never invent scores or friends. For exact physics, appearance and sound quality, test the relevant setting, never claim to have tested how it feels.
  - Something that always goes on (spinning, walking, day and night) needs no step before it.
  - What is on the screen has no place: never touch it or walk to it.
  - He says hours: wait 7200 is fine.
  - For just a placement or a design, use ONLY static checks. Show a relationship using A.distance from B < 10 or A.y > B.y. Test location BEFORE picking something up. Never add a click, a score or an extra rule he didn't ask for.
  - Test one clear cause and the observable result. Avoid redundant checks. Do not add a second colour, countdown, damage or refund to make it interesting. Test an animation on the PART that animates, e.g. Arm.turning is yes. A sound or particle setting needs the named Sound or ParticleEmitter, not sound.volume or me.speed.
  - Use numeric values after < > or is. No "is set", no arithmetic, no commentary after the check. For player movement: me.velocity measures actual motion, me.speed is only a setting. Ordinary walking, jumping and gravity don't prove custom movement.

Example 1. He says: I want a blue door that only opens for people with 10 coins and it should shut again after five seconds
NAME Coin Door
SAY A blue door that opens for players with 10 coins and shuts again after five seconds.
DEMAND "a blue door that only opens for people with 10 coins" | Door is a blue solid door in a frame; touching it with fewer than 10 Coins does nothing
  Door.color is blue
  set Coins to 9
  touch Door
  Door.open stays no
DEMAND "opens for people with 10 coins and it should shut again after five seconds" | touching Door with 10 Coins or more slides it open for five seconds, then it shuts
  set Coins to 10
  touch Door
  Door.open is yes
  wait 4
  Door.open is yes
  wait 3
  Door.open is no
Example 2. He says: The boss should roar and stomp the ground when you get close, so everything shakes
NAME Boss
SAY A boss that roars and stomps when you come close, and the screen shakes.
DEMAND "The boss should roar and stomp the ground when you get close" | Boss is a big figure; when a player is nearer than 20 studs it roars (a deep sound) and stomps: dust bursts at its feet, once every 4 seconds
  go near Boss 40
  sound.playing stays no
  go near Boss 12
  sound.playing becomes yes
  Boss.sparks becomes yes
DEMAND "so everything shakes" | the camera of a player nearer than 20 studs shakes for a second with each stomp
  go near Boss 12
  camera.shaking becomes yes
Example 3. He says: can the hint at the top go away once they have picked up the key
NAME Key Hint
SAY A hint at the top of the screen that goes away once the key is picked up.
DEMAND "the hint at the top" | Hint is a line at the top of the screen that says Find the key
  Hint.there is yes
  screen.text contains "key"
  wait 3
  Hint.there is yes
DEMAND "go away once they have picked up the key" | touching Key picks it up: Key vanishes and Hint fades out within a second
  touch Key
  Key.gone is yes
  Hint.gone is yes

He says: {wish}'''

BUILD = '''Build this small part of a Roblox game completely. A program checks every demand by playing it, so names have to match exactly.
He said: {wish}
{place}
The demands, with the steps the checker will do:
{demands}

Answer with sections only, no other text:
=== build
Luau that makes everything there is to see. It runs once, before the game.
=== server Main
A Script. Everything that counts: damage, coins, doors, spawning.
=== client Main
A LocalScript. Only for keys, camera and what is on the screen. Leave it out if nothing needs it.
(=== module Prices, and "=== server Hit in Sword" for a script inside that tool, are possible too.)

In the build section, and only there, you have:
  make(class, parent, {{properties}}) -> the instance. Parts are anchored and SmoothPlastic unless you say otherwise. parent nil means root.
  root = the folder of this build in workspace. shared = its folder in ReplicatedStorage (RemoteEvents, templates for the client). store = its folder in ServerStorage (templates that the server clones).
  game.StarterGui for ScreenGuis, game.StarterPack for Tools, game.Lighting, game.Teams. Never put anything into workspace itself.
  npc(name, parent, v3(x, y, z) where its feet stand, {{shirt = rgb(), legs = rgb(), skin = rgb(), title = "Shown name", speed = 10, turn = degrees}}) -> a figure with Humanoid and HumanoidRootPart that can walk with Humanoid:MoveTo.
  weld(partA, partB), rgb(r, g, b), v3(x, y, z), v2(x, y), cf(x, y, z)
  Ground is at y = 0: a part of height 2 stands at y = 1. The player arrives on a 12 x 12 pad at 0, 0, 0 and looks towards -z. Keep that pad free unless a demand says otherwise, put things 14 to 40 studs away, mostly towards -z, and nothing that kills or triggers near it. The player is 5 studs tall.
{origin}
Scripts begin like this, and find everything from there:
  local build = workspace:WaitForChild("{name}")            -- server and client
  local shared = game:GetService("ReplicatedStorage"):WaitForChild("{name}")   -- only if you put something in shared
Rules for scripts:
  - Take positions from the parts, never write world coordinates into a script.
  - Things that touch: check hit.Parent for a Humanoid and get the player with Players:GetPlayerFromCharacter. Give every trigger its own debounce, per player where several can use it. A character comes back after dying: use CharacterAdded, and do it for the present character too.
  - Touched does not fire between two anchored parts. Anchored parts move with TweenService or CFrame. A loose part needs Anchored = false.
  - A zone that he walks into (water, a portal, a trigger) has CanCollide = false and is at least 6 studs high, if need be as an extra invisible part. The middle of his HumanoidRootPart is 3 studs above his feet: to know if he is still inside, compare only X and Z with the zone.
  - The server decides, the client shows. Client tells server through a RemoteEvent in shared, and the server checks it again. Values that only a LocalScript changes don't count.
  - What moves for everyone is moved by the server. Camera, ScreenGui and keys only on the client. Text on a screen lives in a ScreenGui that the build section makes; a LocalScript finds it in player.PlayerGui.
  - Current calls only: task.wait, task.spawn, task.delay, AssemblyLinearVelocity, workspace:Raycast, Instance.new without a second argument. Not possible: loadstring, _G, HttpService, MarketplaceService, DataStoreService, asset ids, Animations, MeshPart, BrickColor, GetMouse, HingeConstraint.
  - Sounds that exist on every PC: rbxasset://sounds/electronicpingshort.wav (coin, pling), rbxasset://sounds/button.wav, rbxasset://sounds/snap.mp3, rbxasset://sounds/bass.wav (deep boom), rbxasset://sounds/victory.wav, rbxasset://sounds/swordslash.wav, rbxasset://sounds/swoosh.wav, rbxasset://sounds/splat.wav, rbxasset://sounds/hit.wav. No others. A sound that everybody hears is a Sound in a part, played by the server.
  - Particles: ParticleEmitter with Texture "rbxasset://textures/particles/sparkles_main.dds", smoke_main.dds or fire_main.dds; :Emit(n) for one burst.
It should look like somebody cared: no plain grey bricks. Three to five colours that go together, fitting materials (Wood, Brick, Slate, Metal, Glass, Neon for what matters, CrackedLava), a frame or base or trim around the main thing, a PointLight or Neon where he should look, a sign where it helps (on a post or on the thing, never floating). Readable proportions beside a 5 stud player. On screen: rounded corners (UICorner), a dark see-through panel, FontFace or Font GothamBold, big enough text, sizes in scale or centred with AnchorPoint so that it fits a phone too.
{hints}Keep it compact: loops for repeated things, short names, hardly any comments.
Prefer ONLY === build when possible. Do not copy the example's objects, sounds, GUI or remote. No extra interactions, messages, scores or conditions. Never make a check pass by changing the player's controls, inventing a stat, or displaying words instead of the actual effect. No purchases or product IDs. Real purchases cannot be made; if demonstrating a shop, visibly label it "Pretend shop - play coins only".

The form and the style, shown with another wish (a bell that rings and lights up for 3 seconds when somebody uses it, and counts on the screen):
=== build
local wood, brass = rgb(110, 72, 44), rgb(226, 178, 72)
make("Part", root, {{Name = "Base", Size = v3(10, 1, 8), Position = v3(0, 0.5, -24), Color = rgb(74, 78, 92), Material = "Slate"}})
for _, x in {{-3.5, 3.5}} do
    make("Part", root, {{Name = "Post", Size = v3(1, 9, 1), Position = v3(x, 5.5, -24), Color = wood, Material = "Wood"}})
end
make("Part", root, {{Name = "Beam", Size = v3(9, 1, 1.4), Position = v3(0, 10.5, -24), Color = wood, Material = "Wood"}})
local bell = make("Part", root, {{Name = "Bell", Shape = "Ball", Size = v3(3, 3, 3), Position = v3(0, 8, -24), Color = brass, Material = "Metal"}})
make("PointLight", bell, {{Color = brass, Range = 16, Enabled = false}})
make("Sound", bell, {{Name = "Ring", SoundId = "rbxasset://sounds/electronicpingshort.wav"}})
make("ProximityPrompt", bell, {{ActionText = "Ring", RequiresLineOfSight = false, MaxActivationDistance = 12}})
local gui = make("ScreenGui", game.StarterGui, {{Name = "BellGui", ResetOnSpawn = false}})
local count = make("TextLabel", gui, {{Name = "RingCount", AnchorPoint = v2(0.5, 0), Position = UDim2.fromScale(0.5, 0.03), Size = UDim2.fromOffset(220, 44), BackgroundColor3 = rgb(24, 26, 36), BackgroundTransparency = 0.25, TextColor3 = brass, Font = "GothamBold", TextSize = 24, Text = "Rings: 0"}})
make("UICorner", count, {{CornerRadius = UDim.new(0, 10)}})
make("RemoteEvent", shared, {{Name = "Rung"}})
=== server Main
local build = workspace:WaitForChild("Bell")
local shared = game:GetService("ReplicatedStorage"):WaitForChild("Bell")
local bell, busy, rings = build.Bell, false, 0
bell.ProximityPrompt.Triggered:Connect(function(player)
    if busy then return end
    busy = true
    rings += 1
    bell.Ring:Play()
    bell.PointLight.Enabled = true
    bell.Material = Enum.Material.Neon
    shared.Rung:FireAllClients(rings)
    task.wait(3)
    bell.PointLight.Enabled = false
    bell.Material = Enum.Material.Metal
    busy = false
end)
=== client Main
local shared = game:GetService("ReplicatedStorage"):WaitForChild("Bell")
local gui = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui"):WaitForChild("BellGui")
shared.Rung.OnClientEvent:Connect(function(rings) gui.RingCount.Text = "Rings: " .. rings end)

Now yours, for: {wish}'''

AGAIN = '''The program built and played it. This is what went wrong:
{faults}

These are the demands:
{demands}

This is the whole build now:
{code}

Find the cause and mend it. Answer with only the sections that change, each one complete, in the same form (=== build, === server Name ...). To remove a section write its header and nothing under it. No other text.
How checks work: {how}
The same rules hold: {rules}
{hints}'''

HOW = '''"is" waits up to 3 seconds. "becomes", "changes", "rises", "falls" and "stays" compare with the moment before the last step that was not a wait. X means every instance of that name, or X1, X2 and so on.'''
RULES = 'names as in the demands, positions from the parts, the server decides, current calls only, no asset ids, nothing in workspace itself. In the build section there are make, npc, weld, rgb, v3, cf, root, shared and store.'

DOCTOR = '''A hobby Roblox maker said: {wish}
Somebody made a list of checks for it, and somebody else built it. The build was played. These demands failed:
{failed}

The names in the build: {names}

Look only at the checks, not at the build. For each failed demand decide: is it a fair test of what he said, that every correct build passes?
It is not fair if it asks for something he never said (an exact count, height, text or colour), mistakes a name for something else, looks at the wrong moment (too early, too late, after the thing is over, or before it can begin), sends the player to something that is only on the screen, or leaves out a step that is needed first.
If the result says that it also passes without any script, the check is too weak: an ordinary jump, a thing that merely stands there or a walk must not be enough. Write one that only passes when the special thing he asked for happens (an ordinary jump lifts him 7 studs, so me.y rises by at least 10; he walks at 16; a change that only a script can make). It is fair only if what he wants really needs no script, like a bridge, a sign or a lamp that always glows.
{how}

Answer for each one with either
FAIR 2
or, if it is not fair, the demand written anew, as strict as his words are, with the step that makes it happen and a check of what then happens:
DEMAND 2 "the same words" | what has to be true
  steps and checks, one per line
No other text. Never leave out a part of what he said, and never make a fair check easier.

{language}'''

CHANGE = '''This part of a Roblox game stands in his place. He said at first: {wish}
Its demands, numbered:
{demands}

Its code:
{code}

Now he says: {words}
Change only what he names and keep everything else exactly as it is: same names, places, sizes, colours, texts and behaviour.

Answer in exactly this form, no other text:
SAY one short plain line to him: what changes
NAMES the things that this touches, with commas (the instance names)
DEMAND 2 "his new words, copied" | what has to be true now
  steps and checks as in the others
(A number replaces that demand. DEMAND new "..." | ... adds one. DROP 3 takes one away. Leave out all demands that stay as they are. A changed number, colour or time in an old demand has to be replaced there.)
=== build
(only the sections that change, each one complete)

{language}'''


@dataclass(frozen=True)
class Demand:
    quote: str
    want: str
    steps: tuple                                # his lines, as the model wrote them
    lines: tuple                                # the same, read
    still: bool = False                         # a finished block without a script: what it is made of has to matter, not a script


@dataclass(frozen=True)
class Wish:
    text: str
    name: str = ""
    say: str = ""
    cannot: tuple = ()
    demands: tuple = ()
    left: tuple = ()                            # words of his that no demand covers
    unchecked: tuple = ()
    limits: tuple = None                        # for finished blocks: studioblocks.py knows what of them can't be tried here

    @property
    def untried(self):
        """A setting is not a physics, rendering or audio measurement."""
        if self.limits is not None:
            return self.limits
        limits = list(self.unchecked)
        if re.search(r"(?i)\b(?:slipp\w*|skid\w*|friction|traction|sliding|slide[sd]?)\b", self.text) and re.search(r"(?i)\b(?:ice|icy|floor|ground|player\w*|feet|friction|traction|slipp\w*)\b", self.text):
            limits.append("sliding distance and grip on the surface in Studio")
        if re.search(r"(?i)\b(?:audibility|hearable|occlusion|frame rate|fps|latency|shadows? (?:fall|cast)|blocks? (?:the )?sun)\b", self.text):
            limits.append("the actual engine effect in Studio")
        if re.search(r"(?i)\b(?:friends? list|offline|online status|across servers|global leaderboard)\b", self.text):
            limits.append("real players and other servers")
        if re.search(r"(?i)\b(?:music|songs?|soundtracks?)\b", self.text):
            limits.append("music; only built-in sound effects can be rehearsed")
        if re.search(r"(?i)\b(?:rejoin\w*|saved? (?:across|between)|next (?:visit|session)|after (?:leaving|reconnecting)|first time .{0,24}joins?|every (?:sunday|monday|tuesday|wednesday|thursday|friday|saturday))\b", self.text):
            limits.append("saving across sessions")
        if any(x.get("what") == "playing" for d in self.demands for x in d.lines):
            limits.append("what the sound actually sounds like in Studio")
        if re.search(r"(?i)\b(?:fall|rise|fly|move) (?:faster|slower)\b", self.text) and any(
                x.get('what') == 'speed' and x['who'] != 'me' for d in self.demands for x in d.lines):
            limits.append("actual direction and motion, not just the speed setting")
        if m := re.search(rf"(?i)\btop (\d+|{'|'.join(SMALL)}) (?:stats|scores|statistics)\b", self.text):
            requested = int(m[1]) if m[1].isdigit() else SMALL[m[1].lower()]
            tested = {x["stat"].lower() for d in self.demands for x in d.lines if x.get("act") == "set"
                      and any(y.get("what") == "text" and x["stat"].lower() in str(y.get("want")).lower() for y in d.lines)}
            if len(tested) < requested:
                limits.append(f"ranking {requested} distinct real values")
        return tuple(dict.fromkeys(limits))

    @property
    def invented(self):
        """What is shown with players or scores that are not there: it looks right and is not his game's yet."""
        return tuple(d.quote for d in self.demands if INVENTED.search(d.want))

    @property
    def missing(self):
        """What he asked for and can't have, also when something stands in for it."""
        return tuple((q, why) for q, why in self.cannot if not PURPOSE.match(q))


@dataclass(frozen=True)
class Made:
    wish: Wish
    parts: tuple = ()                           # ((kind, name, into), code)
    tree: tuple = ()                            # what goes into the place
    verdicts: tuple = ()                        # one per demand: "" is yes, otherwise why not
    faults: tuple = ()                          # what is wrong apart from the demands
    asked: int = 0
    bent: int = 0                               # checks written anew on the way
    origin: tuple = (0, 0, 0)
    plan: object = None                         # the blocks it was made of, see studioblocks.py
    code: object = None                         # beside blocks: what is new code, as a build of its own
    proof: object = None                        # how it was tried, when it was made proof first, see studioproof.py. It stays with the build and is played again after each change
    reach: int = 40                             # studs of free ground it needs on each side of its middle

    @property
    def done(self):
        return bool(self.verdicts) and len(self.verdicts) == len(self.wish.demands) and not any(self.verdicts) and not self.faults and not self.wish.missing and not self.wish.left and not self.wish.invented and not self.wish.untried


# ---- his sentence -------------------------------------------------------------------
def value(text):
    text = text.strip().rstrip(".")
    if text.casefold() in YES:
        return YES[text.casefold()]
    if m := re.fullmatch(r'"(.*)"|“(.*)”|\'(.*)\'', text):
        return next(x for x in m.groups() if x is not None)
    if re.fullmatch(r"-?\d+(?:\.\d+)?%?", text):
        return float(text.rstrip("%"))
    return text


NAME = r"[A-Za-z][\w]*"
DO = [
    ("cross", rf"cross ({NAME})"), ("beat", rf"beat ({NAME})"), ("under", rf"go under ({NAME})"), ("unequip", rf"(?:unequip|put away)(?: {NAME})?"),
    ("stand", rf"stand (?:on|in|at) ({NAME})(?: (?:for )?([\d.]+)(?: seconds?| s)?)?"), ("touch", rf"(?:touch|step on|walk into) ({NAME})(?: again)?"), ("walk", rf"walk to ({NAME})"), ("stroll", r"walk()(?: (?:on |away )?(?:for )?([\d.]+)(?: studs)?)?"), ("near", rf"(?:go|stand|be) near (?:to )?({NAME})(?: ([\d.]+)(?: studs)?)?"),
    ("look", rf"look at ({NAME})"), ("use", rf"(?:use|click|sit on|open) ({NAME})(?: again)?"), ("equip", rf"(?:equip|hold up) ({NAME})"), ("attack", rf"(?:attack|hit) ({NAME})(?: with {NAME})?"), ("leave", r"leave(?: .*)?"), ("swing", r"swing(?: .*)?"), ("twice", r"(?:jump twice|double jump).*"), ("jump", r"jump()(?: ([\d.]+))?"),
    ("fall", rf"(?:drop|fall|land) (?:down )?(?:on|onto) ({NAME})(?: (?:from )?([\d.]+)(?: studs)?.*)?"), ("die", r"die"), ("respawn", r"respawn"), ("fall", r"fall()(?: (?:from )?([\d.]+)(?: studs)?)?"), ("wait", r"wait()(?: (?:for )?([\d.]+)(?: ?s| seconds?)?)"),
]
CHECK = re.compile(rf"({NAME})\.(\w+)\s*(is not|isn't|is|contains|becomes|changes|stays|rises|falls|grows|shrinks|>=|<=|>|<|==|=)(?:\s+(?!within )(.+?))?(?:\s+within ([\d.]+)(?: ?s| seconds)?)?")


def read(line):
    """One line of a demand as data, or a ValueError that says what is wrong with it."""
    text = " ".join(re.sub(r"\s+(?:#|//|--|\().*$", "", line.strip(" \t-·•`")).split()).rstrip(".,;")
    text = re.sub(r"^(\S+) (?:contains|is) (.+?) (?:is )?(?:not? yes|no|not|not true|false)(?: yet| longer| any ?more)?$", r"\1 is not \2", text)
    text = re.sub(r"^(\S+) stays ([<>]=?) ", r"\1 \2 ", text)
    if m := re.fullmatch(r"(\w+\.\w+) (?:is )?(under|over|less than|more than|at least|at most) (-?[\d.]+)(?: \w+)?", text):
        sign = {"under": "<", "over": ">", "less than": "<", "more than": ">", "at least": ">=", "at most": "<="}
        text = f"{m[1]} {sign[m[2]]} {m[3]}"
    if m := re.fullmatch(rf"({NAME})\.distance (?:from|to) ({NAME}) (.+)", text):
        if m[1].casefold() == m[2].casefold():
            raise ValueError("measure between different things")
        result = read(f"{m[1]}.distance {m[3]}")
        if m[2].casefold() in ("me", "player"):
            return result
        if isinstance(result, list):
            return [row | dict(other=m[2]) for row in result]
        return result | dict(other=m[2])
    if m := re.fullmatch(r"set sky.time to (\d+(?:\.\d+)?)", text, re.I):
        return dict(act="set", stat="sky.time", n=float(m[1]) % 24)
    if m := CHECK.fullmatch(re.sub(r"\s+(?:any ?more|yet|now|again|still|for good)$", "", text)):
        who, what, op, want, wait = m.groups()
        low, fact = who.casefold(), what if who.casefold() == "me" else what.casefold()
        fact = {"exists": "there", "visible": "there", "spinning": "turning", "rotating": "turning", "glowing": "glows", "lit": "glows", "particles": "sparks", "shut": "closed", "touchable": "solid", "colour": "color", "sound": "playing"}.get(fact, fact)
        row = dict(see=True, who=low if low in OWN or low == "me" else who, what=fact, op={"isn't": "is not", "=": "is", "==": "is"}.get(op, op), slack=.05)
        if wait:
            row["wait"] = min(float(wait), 600)
        if low in OWN and fact not in OWN[low]:
            raise ValueError(f"{who} has only {', '.join(sorted(OWN[low]))}")
        want = value(want) if want else None
        if fact == "closed" and low != "me":
            row["what"], want = "open", not want if isinstance(want, bool) else want
        if fact in ("moving", "turning"):
            row["what"] = dict(moving="moving", turning="turn")[fact]
            still = row["op"] == "stays" or want is False and row["op"] != "is not" or want is True and row["op"] == "is not"
            return row | dict(op="stays" if row["op"] == "stays" else "still" if still else "changes")
        if low == "me" and fact.casefold() in ("distance", "there", "gone", "open", "solid", "count", "gap", "text", "material"):
            raise ValueError(f"me.{what} is no check. How far a thing is from him is X.distance, where he is me.y")
        if low not in OWN and low != "me" and fact not in FACTS and fact != "closed":
            raise ValueError(f"X.{what} is no check. There are {', '.join(sorted(FACTS))}")
        if fact in ("health", "y"):
            row["slack"] = 3.5 if fact == "health" else 1.2
        if row["op"] == "is" and re.match(r"(?:the )?same\b", str(want or "")):
            row["op"], want = "stays", None
        op = row["op"]
        if op in ("changes", "grows", "shrinks"):
            return row
        if op == "stays":
            return row if want is None or str(want) in (f"{who}.{what}", "the same", "same", "unchanged") else [row | dict(op="is", want=want), row | dict(soft=True)]
        if op in ("rises", "falls"):
            if re.search(r"(?i)\b(?:no|not)$|\bthan\b(?! -?[\d.])", str(want or "")):
                raise ValueError(f'"{text}": write {who}.{what} stays, or a plain number: {op} by at least 5')
            if want is not None:
                m = re.fullmatch(r"(?:by |above )?(at least |more than |over |about )?(-?[\d.]+)\b.*", str(want))
                if not m:
                    raise ValueError(f'"{op} {want}" needs a number: {op} by 5')
                row["by"] = abs(float(m[2]))
                if m[1]:
                    row["least"] = True
            return row
        if want is None:
            raise ValueError(f'"{text}" has no value')
        if isinstance(want, str) and (m := re.fullmatch(rf"({NAME})\.(\w+)", want)):
            if (m[1], m[2]) == (who, what):
                raise ValueError(f'"{text}" compares a thing with itself. To see that it did not change write {who}.{what} stays')
            if op not in ("<", ">", "<=", ">=", "is"):
                raise ValueError(f'"{text}" can only compare with < or >')
            return row | dict({"with": [m[1].casefold() if m[1].casefold() in ("me", *OWN) else m[1], m[2]]})
        if op in ("<", ">", "<=", ">=") and not isinstance(want, float):
            raise ValueError(f'"{text}" needs a number or another thing on the right')
        if isinstance(want, str) and (fact in COUNTED or low == "me" and fact.casefold() in COUNTED):
            if not (m := re.fullmatch(r"(?:about |around |at least |over )?(-?[\d.]+)(?: \w+)?", want)):
                raise ValueError(f'"{text}" needs a plain number. To compare with before write rises, falls or stays')
            want = float(m[1])
        if fact == "color" and isinstance(want, str):
            want = want.casefold().split()[-1].replace("gray", "grey") if want.strip() else ""
        if fact == "color" and want not in COLORS:
            raise ValueError(f'"{text}": a colour is one of {", ".join(COLORS)}')
        if isinstance(want, str) and '"' in want:
            raise ValueError(f'"{text}" says more than one thing. One check has one text in quotes and nothing after it')
        if isinstance(want, str) and '"' not in text and len(want.split()) > 4:
            raise ValueError(f'"{text}": a text to look for stands in quotes and is short')
        flag = fact in FLAGS or low == "camera" and fact != "fov"
        if flag and not isinstance(want, bool):
            raise ValueError(f'"{text}": {fact} is yes or no')
        if op == "is not":
            return row | (dict(op="is", want=not want) if isinstance(want, bool) else dict(op="is", want=want, never=True))
        return row | dict(want=want)
    if (m := re.fullmatch(r"(.+?),? (?:(\d+|\w+) times|(twice))(?: in a row)?", text, re.I)) and not re.match(r"(?i)jump\b", text):
        n = 2 if m[3] else SMALL.get(m[2].casefold()) or (int(m[2]) if m[2].isdigit() else 0)
        if n:
            return read(m[1]) | dict(times=min(n, 20))
    if m := re.fullmatch(rf"(?:set|give) (?:me\.)?({NAME}) (?:to |= ?)?(-?[\d.]+)", text, re.I):
        return dict(act="set", stat=m[1], n=float(m[2]))
    if m := re.fullmatch(rf"(?:drop|fall) ([\d.]+)(?: studs)? (?:on|onto) ({NAME})", text, re.I):
        return dict(act="fall", name=m[2], n=float(m[1]))
    if m := re.fullmatch(rf"friends (\d+)(?: on ({NAME})| with ({NAME}))?", text):
        return dict(act="friends", n=float(m[1]), stat=m[3], **(dict(name=m[2]) if m[2] else {}))
    if m := re.fullmatch(rf"climb ({NAME})( behind)?", text):
        return dict(act="climb", name=m[1], back=bool(m[2]))
    if m := re.fullmatch(rf'type ["“](.+)["”] (?:in|into) ({NAME})', text, re.I):
        return dict(act="type", text=m[1], name=m[2])
    if m := re.fullmatch(r"(press|hold|release)(?: (?:the )?(?:key )?)([\w ]+?)(?: key)?(?: (?:for )?([\d.]+)(?: ?s| seconds?)?)?", text, re.I):
        key = m[2].replace(" ", "")
        key = KEYS.get(key.casefold()) or (key.upper() if re.fullmatch(r"[A-Za-z]|[Ff]\d", key) else key if re.fullmatch(r"(?:Left|Right)(?:Shift|Control|Alt)", key) else None)
        if key:
            return dict(act=m[1].casefold(), key=key, **(dict(n=float(m[3])) if m[3] else {}))
        return dict(act="use", name=m[2].replace(" ", ""))
    for act, rule in DO:
        if m := re.fullmatch(rule, text, re.I):
            got = m.groups()
            return dict(act=act, **(dict(name=got[0]) if got and got[0] else {}), **(dict(n=float(got[1])) if len(got) > 1 and got[1] else {}))
    raise ValueError(f'"{line.strip()}" is no step or check')


def helped(kind, code):
    """rgb, v3 and cf belong to the build section. A script that uses them all the same gets them."""
    if kind == "build":
        return code
    seq = tokens(code)
    used = {t for i, (t, _) in enumerate(seq) if t in SHORT and i + 1 < len(seq) and seq[i + 1][0] == "(" and (not i or seq[i - 1][0] not in (".", ":"))}
    return "".join(f"local {n} = {SHORT[n]}\n" for n in sorted(used) if not re.search(rf"(?:local|function)\s+(?:\w+\s*,\s*)*{n}\b", code)) + code


SHORT = dict(rgb="Color3.fromRGB", v3="Vector3.new", v2="Vector2.new", cf="CFrame.new")


def demand(quote, want, rows):
    lines, wrong, kept = [], [], []
    for row in rows:
        try:
            got = read(row)
            lines += got if isinstance(got, list) else [got]
            kept.append(row.strip())
            here = lines[-1]
            if here.get("name") and here["act"] in ("touch", "stand", "use", "attack", "fall") and len(lines) > 1 and lines[-2].get("act") == "walk" and lines[-2]["name"] == here["name"]:
                del lines[-2], kept[-2]         # it would set the thing off already, and the check then looks too late
        except ValueError as e:
            wrong.append(str(e))
    if not any(x.get("see") for x in lines):
        wrong.append(f'the demand "{want}" checks nothing')
    return Demand(quote.strip(), want.strip(), tuple(kept), tuple(lines)), wrong


HEAD = re.compile(r'\s*(?:[-*#]+\s*)?DEMAND\s*(\d+|new)?[:.]?\s*(?:["“](.*?)["”])?\s*(?:\||:|-)?\s*(.*)', re.I)
SOFT = set("""thinking frustrating frustrated annoying boring hoping guess idea going kids kid folks guys anyone everyone's somehow love loves hate wish hey yeah ok wanted think feels felt whole kinda exactly totally definitely probably honestly super-cool a an and are as at be been but by can could did do does doesn't don't feel feels for from get gets give go goes going gonna gotta had has have having he her here him his how i i'd i'll i'm if in instead into is isn't it it's its
just kind kinda let let's lets like little look looks lot make makes making maybe me more my need needs next nice no not now of off ok okay on one only or our out please pretty put really right should simple small so some something somewhere sort still
such super sure than that that's the their them then there there's these they they're thing things think this those to too tiny up us very want wants was wanna way we we'd we'll well were what when where whenever which while who whole will with
without won't would wouldn't yeah you you'd you're your actually add also always any anything around basically because bit cool people players player everyone everybody someone somebody game roblox place build built create satisfying proper properly
every each all other another own same time times them, back again even keep keeps kept see seen feel new real good great awesome fun able using use used actual work works working having being about over under between onto set sets able nearby big""".split())


def words(text):
    return [re.sub(r"'s$", "", w) for w in re.findall(r"[a-z][a-z'’-]+|\d+", text.lower().replace("’", "'"))]


def numbers(text):
    found = {float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)}
    low = words(text)
    for i, w in enumerate(low):
        if w in SMALL and w not in ("one", "zero") and not (w == "hundred" and i and low[i - 1] in SMALL):
            found.add(float(SMALL[w] * (100 if i + 1 < len(low) and low[i + 1] == "hundred" else 1)))
    return found


def uncovered(text, demands, cannot=(), given=()):
    """Words of his that name something and stand in no demand. Said aloud at the end, so that nothing drops out silently."""
    has = set(words(" ".join(d.quote + " " + d.want for d in demands) + " " + " ".join(q for q, _ in cannot)))
    near = lambda w: any(h[:5] == w[:5] or len(w) > 3 and h.startswith(w) or len(h) > 3 and w.startswith(h) for h in has)
    text = re.split(r"(?i)[,;]\s*(?:that|it)(?:'ll| will| would) (?:feel|look|sound)\b", text, maxsplit=1)[0]
    for m in re.finditer(r"(?i)\b(?:so|because|since)\b", text):          # why he wants it is no demand
        if m.start() and PURPOSE.match(text[m.start():]):
            text = text[:m.start()]
            break
    return tuple(w for w in dict.fromkeys(words(text)) if w not in SOFT and len(w) > 2 and w not in has and not near(w) and w not in given)


HINTS = [
    (r"\.rate|\.speed", "ParticleEmitter Rate is a number, Speed is a NumberRange. A character's speed is Humanoid.WalkSpeed, not how far it slides. Do not invent a Speed attribute."),
    (r"\.friction|(?i:slippery|slide less)", "Use a floor's CustomPhysicalProperties = PhysicalProperties.new(0.9, 0.4, 0, 100, 1) to increase grip. Never set WalkSpeed to stop a player."),
    (r"\.brightness|\.range", "Use a PointLight of the exact name inside the part. Check its Range, Color and Brightness."),
    (r"\.volume|\.pitch", "Sound.Volume and Sound.PlaybackSpeed are numbers. For a fade use TweenService on Volume."),
    (r"(?m)^go near", "The number after go near is studs beyond the EDGE of the part, not its centre. Compare distance in a Heartbeat loop, allowing for the radius and the player's height."),
    (r"(?m)^set health", "The checker lowers the real Humanoid.Health. Observe HealthChanged in CharacterAdded on the current and future characters."),
    (r"(?i:wave|dance|swing|squish|rotate|turning)", "Animate the exact named part. For a figure made from anchored coloured parts, change the named limb's CFrame from its starting CFrame in RunService.Heartbeat with math.sin(time()*4); no welds. For a squish animate Size then restore it."),
    (r"(?m)^(?:attack|swing|equip)", "The checker uses a Tool: make it in game.StarterPack with a Handle part (Anchored = false, CanCollide = false), so that the player has it from the start. That one is only the template, each player gets a copy: the code goes into the tool itself, === server Hit in Sword, with local tool = script.Parent. Hit in tool.Activated: look with workspace:GetPartBoundsInRadius(root.Position + root.CFrame.LookVector * 3, 5) for a Humanoid that is not his, once per swing, TakeDamage."),
    (r"(?m)^(?:use|click)", "What is used needs a ProximityPrompt (RequiresLineOfSight = false) or a ClickDetector on that thing itself, or it is a TextButton of that name on the screen."),
    (r"camera\.shaking", "Shake the camera in a LocalScript with humanoid.CameraOffset = Vector3.new(random small numbers) every few hundredths of a second, then back to Vector3.zero. Setting camera.CFrame after task.wait is overwritten and never seen."),
    (r"\.sparks", "Particles: a ParticleEmitter with Enabled = false inside that thing (or a part of it), and emitter:Emit(20) or Enabled = true when it happens. The server does it."),
    (r"\.playing", "The sound: a Sound with a built-in SoundId inside that thing, made in the build section, and sound:Play() on the server at that moment, every time it happens. If that thing vanishes then, hide it (Transparency = 1, CanCollide and CanTouch = false) and destroy it a second later, or the sound is cut off."),
    (r"me\.y (?:rises|>)|me\.jump", "Throw a player up with root.AssemblyLinearVelocity = Vector3.new(0, speed, 0) (height is speed * speed / 392), jump height is humanoid.JumpHeight with UseJumpPower = false. A second jump in the air: a LocalScript, UserInputService.JumpRequest, and if humanoid:GetState() is Freefall and he has not used it yet: root.AssemblyLinearVelocity = Vector3.new(v.X, speed, v.Z). Reset on StateChanged Landed. Slower falling: a VectorForce or, in Heartbeat, AssemblyLinearVelocity with Y not below a limit."),
    (r"(?m)^respawn|deaths", "Where he comes back: keep the checkpoint as an attribute of the player, and in CharacterAdded, after character:WaitForChild('HumanoidRootPart') and task.wait(0.1), character:PivotTo(checkpoint.CFrame + Vector3.new(0, 4, 0))."),
    (r"me\.speed", "Speed is humanoid.WalkSpeed, set on the server; for a key, a RemoteEvent tells the server when it goes down and up."),
    (r"\.distance falls|(?i:follows|chases)", "Something that follows: an npc whose Humanoid:MoveTo(root.Position) is called again every 0.2 seconds, or an anchored part whose CFrame is moved a bit towards the player in Heartbeat."),
    (r"\.turning|\.moving", "Turning or moving for ever: one loop in the server script, with task.wait() and CFrame (anchored parts), or a repeating Tween. The limbs of an npc sway by changing the C0 of its Motor6Ds from their first value (torso['Left Hip'], ['Right Hip'], ['Left Shoulder'], ['Right Shoulder'], HumanoidRootPart.RootJoint) on the server."),
    (r"screen\.text|\.transparency", "Text on the screen: the ScreenGui is made in game.StarterGui, with names as in the demands. The LocalScript waits for it in PlayerGui, and the server tells it what to show through a RemoteEvent or a value it watches. Fading is a Tween of TextTransparency and BackgroundTransparency, then Visible = false."),
    (r"\.open", "To let him through: tween the door out of its way (a full width to the side or a full height up) and set CanCollide = false while it is open. The touch area is the door itself."),
    (r"sky\.", "The time of day is Lighting.ClockTime (0 to 24), moved on by the server in small steps."),
]


MINE = set("health maxhealth speed jump height y x z velocity dead deaths sitting team sparks glows held tools facing size color".split())


def join(rows):
    return ", ".join(rows[:-1]) + " and " + rows[-1] if len(rows) > 1 else "".join(rows)


def called(wish):
    """The names that the checks look for."""
    return sorted({x["name"] for d in wish.demands for x in d.lines if x.get("name")} | {x["who"] for d in wish.demands for x in d.lines if x.get("see") and x["who"] != "me" and x["who"] not in OWN}
                  | {x["other"] for d in wish.demands for x in d.lines if x.get("other")}
                  | {x["with"][0] for d in wish.demands for x in d.lines if x.get("with") and x["with"][0] != "me"})


def hints(wish):
    """How the things that these checks look at are done in Roblox. Only what this list needs."""
    text = "\n".join("\n".join(d.steps) + "\n" + d.want for d in wish.demands)
    found = [h for rule, h in HINTS if re.search(rule, text)]
    if not any(x.get("act") or x.get("op") in ("changes", "rises", "falls", "becomes") or x.get("who") == "me"
               for d in wish.demands for x in d.lines):
        found.append("A static appearance or layout needs ONLY === build. No gameplay or script unless the maker asked for one.")
    kept = {x["stat"] for d in wish.demands for x in d.lines if x.get("act") == "set" and x["stat"].lower() not in ("health", "sky.time")} | {x["what"] for d in wish.demands for x in d.lines if x.get("who") == "me" and x["what"].casefold() not in MINE | {"moving", "turn"}}
    if kept:
        found.append(f'{join(sorted(kept))}: an IntValue or NumberValue of that name in player.leaderstats, made by the server at the start for players that are there already and for those who join. If leaderstats exists already, use it. Read it when it is needed, the checker sets it.')
    if names := called(wish):
        found.insert(0, f"The checker finds things only by their Name. These have to exist, spelled exactly like this: {', '.join(names)}. A thing made of several pieces is a Model of that name; an npc gets it as its first argument.")
    return "How it is done:\n" + "\n".join("  - " + h for h in found) + "\n" if found else ""


def lint(wish):
    """What the list itself leaves open. The numbers and colours he said have to stand in a check, not only in a description."""
    wrong, checks = [], " ".join(" ".join(d.steps) for d in wish.demands).lower()
    seen = {float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", checks)}
    said = numbers(wish.text) - {n for q, _ in wish.cannot for n in numbers(q)}
    for n in sorted(said):
        close = {n, n / 100, n * 60, n * 3600} | {n + d for d in (-1, 1, -.5, .5, 2, -2)}
        if not close & seen and not any(d.lines and n in numbers(d.quote) and sum(1 for x in re.findall(r"\b[A-Za-z]+(\d+)\b", " ".join(d.steps)) if float(x) >= n) for d in wish.demands):
            wrong.append(f"he said {n:g}, and no check has that number")
    for c in COLORS:
        if re.search(rf"\b{c}\b", wish.text.lower()) and not re.search(rf"color (?:is|becomes|is not) (?:\w+ )?{c.replace('gray', 'gr[ae]y').replace('grey', 'gr[ae]y')}\b", checks):
            wrong.append(f"he said {c}, and no check looks at that colour")
    if re.search(r"(?i)\b(?:only|unless|if you have|if they have|enough|until)\b", wish.text) and not re.search(r"(?m)(?:\bstays|\bis no\b|\bis not\b|\bfalls\b|<)", checks):
        wrong.append("he named a condition, so check too that it does not happen without it")
    text = wish.text.lower()
    if re.search(r"\b(?:add|make|build|create|need|want|put)\s+(?:(?:a|the|some|another|new|little|extra|more)\s+)*checkpoints?\b", text) and not re.search(r"\brespawn\b.*\.distance\s*<", checks):
        wrong.append("a checkpoint needs a real return: touch Checkpoint, respawn, Checkpoint.distance < 8 on separate lines")
    if re.search(r"\b(?:next to|beside|right after the|by the|behind the|in front of the)\b", text) and not re.search(r"\.distance (?:from|to)|\.[xyz] [<>]", checks):
        wrong.append("check the requested placement of the two things: A.distance from B < 10, or compare their x, y or z coordinates")
    if re.search(r"\bhealth (?:bar|meter|display|counter)\b", text) and not re.search(r"\bset health\b|\b(?:touch|attack|drop|fall|use)\b", checks):
        wrong.append("check a health display on damage: set health to 20 then check the displayed value, colour or size")
    if re.search(r"\b(?:pick up|collect|grab)\w*\b", text) and not re.search(r"\b(?:touch|stand|walk|use|press|equip|attack)\b", checks):
        wrong.append("actually take the pickup, then check its effect on the player")
    for d in wish.demands:
        now = {}
        for x in d.lines:
            if x.get("act"):
                now = {}
            elif x["op"] == "is" and isinstance(x.get("want"), bool) and not x.get("never"):
                key, yes = (x["who"], "there" if x["what"] == "gone" else x["what"]), x["want"] != (x["what"] == "gone")
                if now.setdefault(key, yes) != yes:
                    wrong.append(f'"{d.want}" wants {x["who"]} to be there and gone, or open and shut, at the same moment. A step is missing between them')
    if wish.left:
        wrong.append("no demand covers these words of his: " + ", ".join(wish.left))
    return wrong


IMPOSSIBLE = re.compile(r"(?i)\b(?:robux|real money|purchas\w*|game ?pass\w*|dev(?:eloper)? products?|sav(?:e|es|ed|ing)|next time|tomorrow|come back|comes back|rejoin\w*|global\w*|all[- ]time|musics?|songs?|tracks?|soundtracks?|pictures?|images?|photos?|mesh\w*|emotes?|avatars?|badges?|voice\w*|friends?|servers?)\b")


INVENTED = re.compile(r"(?i)\b(?:sample|made[- ]up|fake|placeholder|invented|imaginary)\s+(?:\w+\s+){0,2}?(?:players?|names?|people|users?|scores?|data|entries|rows)\b")
PURPOSE = re.compile(r"(?i)(?:and )?(?:so|because|since)\b(?: that)?(?: (?:it|they|people|players?|(?:new|other|the|my|some|all) \w+|kids|everyone|everybody|nobody|anyone|you|i|we|there))?(?:(?:'s| is| isn't| are| aren't| was)(?! (?:only|gone|open|closed|solid))| (?:actually |really |always |don't |doesn't |can |can't |will |won't )*(?:feels?|looks?|knows?|sees?|stops? (?:rage-?)?(?:quitting|complaining|leaving|getting|falling|dying|asking|losing)|rage|quits?|enjoys?|remembers?|learns?|have to|has to|finds?|notices?|understands?|tell|spot|get lost|have a (?:shot|chance|reason))\b).*")


def understood(text, reply):
    """The model's list, read. Gives the wish and what is wrong with the list."""
    name, say, cannot, blocks = "", "", [], []
    for line in reply.replace("**", "").splitlines():
        if not line.strip() or line.strip().startswith("```"):
            continue
        if m := HEAD.fullmatch(line):
            blocks.append((m[2] or "", m[3], []))
        elif not blocks and (m := re.fullmatch(r"\s*(NAME|SAY|NOT)[:\s]\s*(.+)", line)):
            if m[1] == "NAME":
                name = " ".join(re.findall(r"[A-Za-z0-9]+", m[2])[:4])[:32]
            elif m[1] == "SAY":
                say = m[2].strip()[:300]
            elif (n := re.match(r'["“](.+?)["”]\s*[|:,-]*\s*(.*)', m[2])):
                cannot.append((n[1], n[2][:200]))
            elif m[2].strip(" .-").casefold() not in ("none", "nothing", "n/a", "nothing here"):
                cannot.append(("", m[2].strip()[:200]))
        elif blocks:
            blocks[-1][2].append(line)
    # models like to fill that line in. It counts only for his own words and for what really can't be had
    cannot = [(q, why) for q, why in cannot if IMPOSSIBLE.search(q) and q.casefold().strip(" .") in " ".join(text.casefold().split())]
    demands, wrong = [], []
    for quote, want, rows in blocks[:10]:
        d, bad = demand(quote, want, rows)
        demands.append(d)
        wrong += bad
    # Why he wants it is nothing to check: "so new players know where they are"
    demands = [d for d in demands if not PURPOSE.match(d.quote)] if any(not PURPOSE.match(d.quote) and any(x.get("see") for x in d.lines) for d in demands) else demands
    if not demands:
        wrong.append("there is no DEMAND")
    wish = Wish(text, name or "New Part", say or text, tuple(cannot), tuple(demands), unchecked=tuple(wrong))
    wish = replace(wish, left=uncovered(text, wish.demands, wish.cannot))
    return wish, wrong


# ---- the code ---------------------------------------------------------------------------
@functools.cache
def api():
    return json.loads(Path(__file__).with_name("studioapi.json").read_text("utf-8"))


@functools.cache
def source(name):
    return Path(__file__).with_name(name + ".luau").read_text("utf-8")


SERVICES = set("""Players Workspace Lighting ReplicatedStorage ServerStorage ServerScriptService StarterGui StarterPack StarterPlayer Teams SoundService TextChatService RunService TweenService
UserInputService ContextActionService CollectionService Debris PathfindingService ProximityPromptService GuiService""".split())
BANNED = {
    "HttpService": "nothing may go to the internet", "MarketplaceService": "no purchases", "DataStoreService": "nothing can be saved here", "TeleportService": "no teleports to other places", "InsertService": "no assets",
    "MessagingService": "nothing may leave the place", "MemoryStoreService": "nothing can be saved here", "AssetService": "no assets", "BadgeService": "badges need a published game", "ScriptContext": "", "LogService": "", "TestService": "", "HttpRbxApiService": "",
    "ChangeHistoryService": "", "ScriptEditorService": "", "CoreGui": "", "PluginManager": "", "StudioService": "", "loadstring": "", "getfenv": "", "setfenv": "", "_G": "use a RemoteEvent or a ModuleScript", "shared_": "", "plugin": "", "debug": "",
    "GetObjects": "", "LoadAsset": "", "LoadAssetAsync": "", "LoadLibrary": "", "RequestAsync": "", "GetAsync": "", "PostAsync": "", "PromptPurchase": "", "PromptProductPurchase": "", "PromptGamePassPurchase": "", "Kick": "", "BanAsync": "",
    "BodyVelocity": "deprecated, use AssemblyLinearVelocity or LinearVelocity", "BodyPosition": "deprecated, use AlignPosition", "BodyGyro": "deprecated, use AlignOrientation", "BodyForce": "deprecated, use VectorForce", "BodyThrust": "deprecated", "BodyAngularVelocity": "deprecated, use AngularVelocity",
    "SetPrimaryPartCFrame": "deprecated, use PivotTo", "GetPrimaryPartCFrame": "deprecated, use GetPivot", "FindPartOnRay": "deprecated, use workspace:Raycast", "FindPartOnRayWithIgnoreList": "deprecated, use workspace:Raycast", "FindPartsInRegion3": "deprecated, use GetPartBoundsInBox",
    "LoadAnimation": "animations need an asset", "GetMouse": "use UserInputService", "BrickColor": "use Color with Color3.fromRGB", "MeshPart": "needs an asset", "HingeConstraint": "turn it with TweenService", "Animation": "animations need an asset"}
SERVER_ONLY, CLIENT_ONLY = {"ServerStorage", "ServerScriptService", "OnServerEvent", "OnServerInvoke", "FireClient", "FireAllClients", "InvokeClient"}, {"UserInputService", "ContextActionService", "LocalPlayer", "OnClientEvent", "OnClientInvoke", "FireServer", "InvokeServer", "RenderStepped", "PreRender", "BindToRenderStep", "CurrentCamera"}
TOKEN = re.compile(r"""--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|0[xX][\da-fA-F_]+|\d[\d_]*(?:\.\d*)?(?:[eE][+-]?\d+)?|[A-Za-z_]\w*|\.\.\.|\.\.=?|[=~<>+\-*/%^]=|::|->|//=?|.|\n""", re.S)
ASSET = re.compile(r"(?i)rbxassetid|rbxthumb|https?:|roblox\.com")
BUILTIN = re.compile(r"rbxasset://(?:sounds/(?:electronicpingshort\.wav|button\.wav|snap\.mp3|bass\.wav|victory\.wav|swordslash\.wav|swordlunge\.wav|unsheath\.wav|swoosh\.wav|splat\.wav|hit\.wav|clickfast\.wav|switch\.wav|collide\.wav|uuhhh\.mp3)|textures/(?:face\.png|particles/(?:sparkles_main|smoke_main|fire_main|explosion01_\w+_main)\.dds)|fonts/families/\w+\.json)")


def tokens(code):
    """(text, line) of everything that is no comment and no space."""
    line, out = 1, []
    for m in TOKEN.finditer(code):
        t = m[0]
        if not t.isspace() and not t.startswith("--"):
            out.append((t, line))
        line += t.count("\n")
    return out


def allowed(kind, name, code):
    """The allow-list. Gives what is wrong, with the line."""
    wrong, seq = [], tokens(code)
    where = f"{name}, line "

    def bad(line, text):
        wrong.append(f"{where}{line}: {text}")

    for i, (t, line) in enumerate(seq):
        before, after = seq[i - 1][0] if i else "", seq[i + 1][0] if i + 1 < len(seq) else ""
        if t[0] in "\"'`[" and len(t) > 1:
            if ASSET.search(t):
                bad(line, "asset ids and addresses are not allowed")
            for x in re.findall(r"rbxasset://[^\"'`\s]*", t):
                if not BUILTIN.fullmatch(x):
                    bad(line, f"{x} is not one of the built-in files")
            for x in re.findall(r"\w+", t):
                if x.endswith("Service") and x in BANNED:
                    bad(line, f"{x} is not allowed. {BANNED[x]}")
        elif t in BANNED and (before not in (".",) or not after == "="):
            bad(line, f"{t} is not allowed" + (f": {BANNED[t]}" if BANNED[t] else ""))
        elif t == "GetService" or t == "FindService":
            arg = seq[i + 2][0].strip("\"'") if i + 2 < len(seq) and after == "(" else after.strip("\"'")
            if arg not in SERVICES:
                bad(line, f"the service {arg} is not allowed here")
        elif t == "game" and before != "." and after not in (":", "."):
            bad(line, "use game only as game:GetService(...)")
        elif t == "game" and after == "." and seq[i + 2][0] not in SERVICES:
            bad(line, f"game.{seq[i + 2][0]} is not allowed")
        elif t in ("wait", "spawn", "delay") and before not in (".", ":", "function", "local") and after == "(":
            bad(line, f"{t}() is deprecated, use task.{t}")
        elif kind == "server" and t in CLIENT_ONLY and t != "CurrentCamera":
            bad(line, f"{t} only exists in a client script")
        elif kind == "client" and t in SERVER_ONLY:
            bad(line, f"{t} only exists in a server script")
        elif before == ":" and after in ("(", "{") or before == ":" and after[:1] in "\"'":
            if t not in methods() and not re.search(rf"function\s+[\w.]*[.:]{t}\b|\b{t}\s*=\s*function|\.{t}\s*=", code):
                bad(line, f"there is no method :{t}()")
    if kind == "server" and re.search(r"\.CharacterAdded\b", code) and "PlayerAdded" not in code:
        wrong.append(f"{name}: it only knows players that are there when it starts. Connect Players.PlayerAdded as well, and do the same for each new player")
    return wrong


@functools.cache
def methods():
    found = {x for c in api()["classes"].values() for x in c["calls"]}
    return found | set("""Connect Once Wait Disconnect ConnectParallel Dot Cross Lerp FuzzyEq Inverse ToWorldSpace ToObjectSpace PointToWorldSpace PointToObjectSpace VectorToWorldSpace VectorToObjectSpace GetComponents ToEulerAnglesXYZ
ToEulerAnglesYXZ ToOrientation ToAxisAngle Orthonormalize ToHSV ToHex GetEnumItems NextNumber NextInteger NextUnitVector Shuffle Clone AddToFilter Abs Floor Ceil Sign Max Min Angle LoadCharacter ToString
format sub lower upper find match gmatch gsub rep split len byte reverse""".split())


def guarded(code):
    """The same code, and a loop that never waits is cut off with its line instead of hanging the rehearsal."""
    out, last, loops = [], 0, []
    for m in TOKEN.finditer(code):
        t = m[0]
        if t in ("while", "for"):
            loops.append(t)
        elif t == "do" and loops:
            loops.pop()
            out.append(code[last:m.end()] + " __step();")
            last = m.end()
        elif t == "repeat":
            out.append(code[last:m.end()] + " __step();")
            last = m.end()
    return "".join(out) + code[last:]


def tool(name):
    """luau or luau-analyze, from the folder that he set. Never searched for."""
    base = Path(os.environ.get("TERPPILOT_LUAU", ""))
    if not base.is_absolute() or base.name.lower() not in ("luau-analyze.exe", "luau-analyze") or not base.is_file():
        raise pc.Trouble("Set TERPPILOT_LUAU to the full path of luau-analyze.exe. See Coding by voice.")
    found = base.with_name(name + base.suffix)
    if not found.is_file():
        raise pc.Trouble(f"{found.name} has to lie beside {base.name}. Unzip the whole Luau download.")
    return found


def launch(program, seconds, name="luau", args=()):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "part.luau"
        path.write_text(program, encoding="utf-8")
        try:
            return subprocess.run([str(tool(name)), *args, str(path)], cwd=folder, timeout=seconds, shell=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            return None
        except OSError:
            raise pc.Trouble("The Luau checker did not run. Nothing changed.") from None


HELPERS = "make weld npc root shared store rgb v3 v2 cf".split()
GLOBALS = "game workspace script Vector3 Vector2 CFrame Color3 UDim UDim2 NumberRange NumberSequence NumberSequenceKeypoint ColorSequence ColorSequenceKeypoint Enum TweenInfo Font PhysicalProperties Rect Ray RaycastParams OverlapParams Random Instance task typeof time tick warn elapsedTime".split()


def analyzed(kind, name, code):
    """Luau's own checker: syntax, and names that exist nowhere."""
    have = GLOBALS + (HELPERS if kind == "build" else [])
    used = {t for t, _ in tokens(code)}
    given = [g for g in have if g in used]
    head = f"local {', '.join(given)} = ...; " if given else ""
    got = launch("--!nonstrict\n" + head + code, 15, "luau-analyze")
    if got is None:
        raise pc.Trouble("The Luau checker did not answer. Nothing changed.")
    wrong = []
    for line, text in re.findall(r"\((\d+),\d+\): (.+)", got.stdout + got.stderr):
        if text.startswith("SyntaxError") or "Unknown global" in text:
            missing = re.search(r"Unknown global '(\w+)'", text)
            own = missing and missing[1] in HELPERS and " It exists only in the build section: in a script use Instance.new, and make what is there from the start in the build section."
            wrong.append(f"{name}, line {int(line) - 1}: {text.split('; consider')[0]}{own or ''}")
    return wrong


def literal(v):
    if isinstance(v, dict):
        return "{" + ",".join(f"[{literal(k)}]={literal(x)}" for k, x in v.items() if x is not None) + "}"
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(map(literal, v)) + "}"
    if isinstance(v, str):
        return '"' + "".join(c if " " <= c < "\x7f" and c not in '"\\' else "\\u{%x}" % ord(c) for c in v) + '"'
    return "nil" if v is None else json.dumps(v, allow_nan=False)


@functools.cache
def world():
    return "local API=" + literal(api()) + " local q="


def rehearse(q, seconds=30):
    got = launch(world() + literal(q) + "\n" + source("studioworld"), seconds)
    if got is None:
        return dict(bad="it never came to an end: a loop without task.wait, or far too many parts")
    try:
        return json.loads(got.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return dict(bad="the rehearsal broke off: " + (got.stderr or got.stdout).strip()[:300])


PART = re.compile(r"(?m)^\s*(?:#+\s*)?===+\s*(build|server|client|module)\b[ :]*([\w ]*?)(?:\s+in\s+([\w ]+?))?\s*=*\s*$")


def sections(reply):
    found, text = {}, re.sub(r"(?m)^\s*```\w*\s*$", "", reply)
    marks = list(PART.finditer(text))
    for i, m in enumerate(marks):
        code = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)].strip("\n")
        name = "Build" if m[1] == "build" else re.sub(r"\W", "", m[2]) or m[1].title()
        found[m[1], name, (m[3] or "").strip()] = helped(m[1], code) if code.strip() else None
    return found


def shown(parts):
    return "\n".join(f"=== {k}{'' if k == 'build' else ' ' + n}{' in ' + i if i else ''}\n{code}" for (k, n, i), code in parts)


def merged(old, new):
    """The new sections in place of the old ones. A script is known by its kind and name, wherever it lies now."""
    parts = dict(old)
    for key, code in new.items():
        before = next((c for k, c in parts.items() if k[:2] == key[:2]), None)
        if code is not None and before and (not tokens(code) or re.search(r"(?i)--.*\b(?:see above|unchanged|same as (?:before|above)|rest of|as before|omitted)\b", code) and len(code) < .7 * len(before)):
            continue                            # "-- (see above)" is no script: the old one stays
        for k in [k for k in parts if k[:2] == key[:2]]:
            if code is None or k != key:
                del parts[k]
        if code is not None:
            parts[key] = code
    return tuple(sorted(parts.items(), key=lambda x: ("build server client module".split().index(x[0][0]), x[0][1])))


def listed(demands):
    return "\n".join(f'{i}. "{d.quote}" | {d.want}\n' + "\n".join("     " + s for s in d.steps) for i, d in enumerate(demands, 1))


def grown(v):
    return v[0] if v and isinstance(v[0], dict) else {}


# ---- does it stand, does it work ---------------------------------------------------------
def looks(tree):
    """Parts nobody painted, and files that are not on every PC."""
    wrong, seen = [], [x for x in tree if "Size" in x["props"] and x["class"] in ("Part", "WedgePart", "CornerWedgePart", "TrussPart", "SpawnLocation", "Seat", "VehicleSeat") and x["props"].get("Transparency", 0) < .95]
    grey = [x["name"] for x in seen if "Color" not in x["props"] and x["props"].get("Material", ["E", "Material", "SmoothPlastic"])[2] in ("Plastic", "SmoothPlastic")]
    if grey:
        wrong.append("these parts have no colour: " + ", ".join(dict.fromkeys(grey)))
    kinds = {tuple(round(c, 1) for c in x["props"]["Color"][1:]) for x in seen if "Color" in x["props"]}
    if len(seen) > 3 and len(kinds) < 2:
        wrong.append("everything has the same colour")
    for x in tree:
        for k, v in x["props"].items():
            if isinstance(v, str) and (ASSET.search(v) or v.startswith("rbxasset") and not BUILTIN.fullmatch(v)):
                wrong.append(f"{x['name']}.{k}: {v} is not one of the built-in files")
        if x["class"] in ("TextLabel", "TextButton") and x["props"].get("Text", "Label") == "Label":
            wrong.append(f"{x['name']} still says Label")
    return wrong


EMPTY = "this also passes on the damaged build with no scripts at all; test the actual effect, not just the scenery or default controls"


def damaged(tree):
    """A prop with the right name and none of the design. Keep references and hierarchy intact."""
    for op in tree:
        if op["op"] != "new":
            continue
        props = {}
        cls = op["class"]
        if cls in ("Part", "WedgePart", "CornerWedgePart", "Seat", "VehicleSeat", "TrussPart", "SpawnLocation"):
            props = dict(Anchored=op["props"].get("Anchored", True), Transparency=1, CanCollide=False, Size=["V3", 1, 1, 1])
        elif cls in ("TextLabel", "TextButton", "TextBox"):
            props = dict(Visible=False, Text="")
        elif cls in ("Frame", "ImageLabel", "ImageButton"):
            props = dict(Visible=False)
        elif cls in ("PointLight", "SpotLight", "SurfaceLight", "Beam", "Trail", "Sparkles", "Fire", "Smoke", "Highlight", "ParticleEmitter", "BillboardGui", "ScreenGui", "SurfaceGui"):
            props = dict(Enabled=False)
        yield op | dict(props=props, attrs={}, tags=[])


def acts(d):
    """Does he do something in it that a script has to answer? Going there to look is only that, unless he said "when"."""
    looking = {"wait", "look"} if WHEN.search(d.quote) else {"wait", "look", "near", "walk", "stroll", "leave"}
    return any(x.get("act") and x["act"] not in looking for x in d.lines)


WHEN = re.compile(r"(?i)\b(?:when|if|once|after|until|whenever|as soon as|while|every|each time|near|close)\b")


def proves(line):
    """A check that something happens, not one that nothing does."""
    return bool(line.get("see")) and line["op"] not in ("stays", "still") and not line.get("never") and line.get("want") is not False


class Rehearsal:
    """Builds and plays one version. `others`: what stands in the place from earlier builds, so that they work together."""

    def __init__(self, wish, parts, others=(), origin=(0, 0, 0), ours=False):
        self.wish, self.parts, self.others, self.origin, self.ours = wish, parts, others, origin, ours        # ours: hand-written blocks, read by Luau's checker in lab/roblox_test.py

    def tree(self):
        """The instances as data, or what is wrong with the code."""
        wrong = []
        if not any(k[0] == "build" for k, _ in self.parts):
            wrong.append("there is no === build section")
        for (kind, name, _), code in () if self.ours else self.parts:
            wrong += allowed(kind, name if kind != "build" else "build", code) or analyzed(kind, name if kind != "build" else "build", code)
        if wrong:
            return (), wrong[:12]
        got = rehearse(dict(mode="build", name=self.wish.name, build=guarded(dict((k[0], c) for k, c in self.parts)["build"]), origin=self.origin,
                            scripts=[dict(kind=k, name=n, into=i or None, source=c) for (k, n, i), c in self.parts if k != "build"]))
        if got.get("bad"):
            return (), [got["bad"]]
        tree = [x | dict(props=grown(x["props"]), attrs=grown(x["attrs"])) for x in got["tree"]] + [x | dict(props=grown(x["props"]), old=grown(x["old"])) for x in got["sets"]]
        wrong = [f"{x} was put into workspace itself. Everything belongs into root" for x in got["stray"] if x != self.wish.name]
        if len(tree) > 1500:
            wrong.append(f"{len(tree)} instances are too many. Stay under 1500")
        return tuple(tree), wrong + ([] if self.ours else looks(tree))

    def played(self, tree, *, together=False):
        """Every demand in a world of its own, all at the same time. Gives why each is not met, and what else is wrong."""
        ops = [x | dict(source=guarded(x["source"])) if x.get("source") else x for x in tree]
        others = [[x | dict(source=guarded(x["source"])) if x.get("source") else x for x in t] for t in self.others]
        common = dict(mode="play", name=self.wish.name, trees=[*others, ops], writer=source("studioput"), judge=source("studiojudge"))
        jobs = [common | dict(demand=d.lines, limit=60 + sum(x.get("n") or 0 for x in d.lines if x.get("act") == "wait") + 14 * len(d.lines) + sum(x.get("wait") or 0 for x in d.lines) + 95 * sum(x.get("act") == "beat" for x in d.lines)) for d in self.wish.demands]
        with ThreadPoolExecutor(min(4, len(jobs) + 1)) as pool:
            idle, *plays = pool.map(rehearse, [common | dict(mode="idle"), *jobs])
            verdicts = self.proving([self.why(d, r) for d, r in zip(self.wish.demands, plays)], jobs, others, ops, pool, together)
        faults = [idle["bad"]] if idle.get("bad") else []
        faults += [f"script error: {e}" for e in dict.fromkeys(e for r in (idle, *plays) for e in r.get("errors") or ())]
        if not faults:
            faults += [f"{x} falls down. Anchor it or weld it to something that is" for x in dict.fromkeys(idle.get("fell") or ()) if not self.loose(x)]
            faults += [f"{x} is partly outside the screen" for x in idle.get("off") or ()] + [f"{x} has no size on the screen" for x in idle.get("blank") or ()]
            if not idle.get("alive"):
                faults.append("the player dies without doing anything")
        return verdicts, tuple(faults[:8])

    def proving(self, verdicts, jobs, others, ops, pool, together):
        """A check is one complete play-through, including its setup. It must distinguish both controls.
        Preserve the scenery when testing behaviour; a missing button would otherwise mask a dead handler.
        For static demands keep names and classes, not the look. Never take a broken rehearsal as proof.
        """
        here = [i for i, v in enumerate(verdicts) if not v]
        if not here:
            return tuple(verdicts)
        bare = [x | dict(source="") if x.get("source") else x for x in ops]
        dull = list(damaged(bare))
        scripted = any(x.get("source") for x in ops)
        trials = []
        for i in here:
            d = self.wish.demands[i]
            dynamic = any(x.get("op") in ("becomes", "changes", "rises", "falls") for x in d.lines)
            response = acts(d) and any(proves(x) and x["what"] not in ("there", "color", "material", "count") for x in d.lines)
            script = dynamic or response or scripted and not self.ours and len(jobs) == 1 and not any(x.get("what") in MEASURED for x in d.lines)
            script = script and not d.still
            trials.append((i, "empty build", jobs[i] | dict(trees=[] if together else others, control=True)))
            if together:
                # Leave the shared contract running; remove one server behaviour at a time.
                full = jobs[i]["trees"]
                for index in range(1, len(full)):
                    trees = full.copy()
                    trees[index] = [op | dict(source="") if op.get("source") else op for op in full[index]]
                    trials.append((i, f"damaged part {index}", jobs[i] | dict(trees=trees, control=True)))
            else:
                trials.append((i, "damaged build", jobs[i] | dict(trees=[*others, bare if script else dull], control=True)))
        for (i, label, _), result in zip(trials, pool.map(rehearse, [q for _, _, q in trials])):
            lines = result.get("lines")
            if result.get("bad") or result.get("errors") or result.get("stopped") or not lines:
                verdicts[i] = f"not tried: the {label} comparison broke off: {result.get('bad') or result.get('errors') or result.get('stopped')}"
            elif lines[-1].get("ok"):
                if label == "empty build":
                    verdicts[i] = "this also passes on an empty build with no scripts at all"
                elif not verdicts[i]:
                    verdicts[i] = f"the play-through still passes with {label}" if together else EMPTY if scripted else "this also passes on a damaged build; check what is special about the part"
        return tuple(verdicts)

    def loose(self, name):
        bare = re.sub(r"\d+$", "", name).casefold()
        return any(bare in " ".join(d.steps).casefold() for d in self.wish.demands)

    @staticmethod
    def why(d, got):
        if got.get("bad") or got.get("stopped"):
            return got.get("bad") or "the check broke off: " + str(got["stopped"]).splitlines()[0][:200]
        rows = [r for r in d.steps]
        lines = got.get("lines") or []
        if lines and lines[-1]["ok"] and len(lines) >= len(d.lines):
            return ""
        if not lines:
            return "nothing could be checked"
        bad = lines[-1]
        at, n = bad["n"], 0
        text = rows[-1]
        for row in rows:                        # one written line can be two checks
            got_ = read_quiet(row)
            n += len(got_)
            if n >= at:
                text = row
                break
        return f'"{text}" failed: {bad.get("why") or "no"}' + (f" ({bad['after']:g} seconds after the step)" if bad.get("after") else "")


def read_quiet(row):
    try:
        got = read(row)
    except ValueError:
        return []
    return got if isinstance(got, list) else [got]


def told(made):
    """What is wrong, for the model."""
    rows = [f"- Demand {i} ({d.want}): {v}" for i, (d, v) in enumerate(zip(made.wish.demands, made.verdicts), 1) if v]
    return "\n".join(rows + [f"- {f}" for f in made.faults])


def grade(made):
    """The better of two versions: more demands met, then fewer faults."""
    return sum(1 for v in made.verdicts if not v), -len(made.faults)


def checked(wish, parts, others=(), origin=(0, 0, 0)):
    r = Rehearsal(wish, parts, others, origin)
    tree, wrong = r.tree()
    if not tree:
        return Made(wish, parts, (), tuple("it could not be built" for _ in wish.demands), tuple(wrong), origin=origin)
    verdicts, faults = r.played(tree)
    return Made(wish, parts, tree, verdicts, tuple(wrong) + faults, origin=origin)


PLACE = "The place is an ordinary baseplate{more}."


def place(outline):
    return PLACE.format(more=" with these parts in it already, which stay as they are and can be used by name:\n" + outline if outline else ", nothing else is there yet")


def listen(ask, text, outline=""):
    """His sentence as a list. Only revisit a list with holes. Never discard a check that would not parse."""
    prompt = DEMANDS.replace("{grammar}", GRAMMAR).replace("{place}", place(outline)).replace("{wish}", text)
    wish, wrong = understood(text, ask(prompt))
    asked = 1
    if wrong or (holes := lint(wish)):
        wrong = wrong or holes
        again, still = understood(text, ask(prompt + "\n\nYour list was:\n" + as_text(wish) + "\n\nWrong with it:\n" + "\n".join("- " + w for w in wrong[:10]) + "\nWrite the whole list again, in the same form."))
        asked = 2
        if len(still) + len(lint(again)) <= len(wish.unchecked) + len(lint(wish)) and again.demands:
            wish = again
        if wish.unchecked:
            faults = "\n".join(wish.unchecked)
            repair = ("Fix only the invalid lines in this Roblox play test. The maker requested: " + text +
                      "\nReturn NAME, SAY and every DEMAND, quote and check, with no extra lines. Do not drop any requested feature. "
                      "Express the invalid lines with the steps below or use NOT \"his words\" | why.\n" +
                      GRAMMAR + "\n\n" + as_text(wish) + "\nInvalid:\n" + faults)
            fixed, errors = understood(text, ask(repair))
            asked += 1
            if fixed.demands and not errors and len(lint(fixed)) <= len(lint(wish)):
                wish = fixed
    good = tuple(d for d in wish.demands if any(x.get("see") for x in d.lines))
    lost = tuple(w for d in wish.demands if d not in good for w in words(d.quote) if w not in SOFT)
    unresolved = tuple(w for w in lint(wish) if not w.startswith("no demand covers"))
    return replace(wish, demands=good, left=tuple(dict.fromkeys(wish.left + lost)), unchecked=wish.unchecked + unresolved), asked


def as_text(wish):
    return "\n".join([f"NAME {wish.name}", f"SAY {wish.say}", *(f'NOT "{q}" | {why}' for q, why in wish.cannot), *(f'DEMAND "{d.quote}" | {d.want}\n' + "\n".join("  " + s for s in d.steps) for d in wish.demands)])


def effects(demand):
    """Repair may rename or retime an assertion, not reverse an outcome or discard the measured effect."""
    facts = {"open", "playing", "sparks", "color", "material", "text", "dead", "solid", "glows", *MEASURED}
    return {(x["what"], x.get("want") if isinstance(x.get("want"), bool) or x["what"] == "color" else None)
            for x in demand.lines if x.get("what") in facts and x["op"] not in ("stays", "still")}


def bent(wish, reply, failed=()):
    """Checks that the model wrote anew because they were wrong. The words stay his, and a check may not get easier.
    failed: which ones it was asked about. Small models give them other numbers, so its quote counts too."""
    demands, count = list(wish.demands), 0
    for m in re.finditer(r"(?ms)^\s*(DEMAND\s*\d+.*?)(?=^\s*DEMAND|^\s*===|\Z)", reply.split("===")[0].replace("**", "")):
        head, *rows = [x for x in m[1].splitlines() if x.strip() and not x.strip().startswith("```")]
        h = HEAD.fullmatch(head)
        i = int(h[1]) - 1 if h and h[1] and h[1].isdigit() else -1
        if failed and i not in failed:
            said = set(words(h[2] or h[3])) if h else set()
            i = max(failed, key=lambda n: len(said & set(words(demands[n].quote))))
        if not h or not 0 <= i < len(demands) or not rows:
            continue
        old = demands[i]
        new, errors = demand(old.quote, h[3] or old.want, rows)
        if errors:
            continue
        if not effects(old) <= effects(new):
            continue
        did = [{x["act"] for x in d.lines if x.get("act") and x["act"] not in ("wait", "look")} for d in (old, new)]
        hard = [sum(1 for x in d.lines if x.get("see") and x["what"] not in ("there", "count")) for d in (old, new)]
        if did[0] and not did[1] or hard[0] and not hard[1] or new.lines == old.lines:
            continue
        demands[i], count = new, count + 1
    fresh = replace(wish, demands=tuple(demands))
    return (fresh, count) if count and len(lint(fresh)) <= len(lint(wish)) else (wish, 0)


def examined(ask, made, others, origin):
    """A failed check can be wrong itself. One question about the checks alone, before anybody touches the build."""
    failed = []
    for i, (d, v) in enumerate(zip(made.wish.demands, made.verdicts), 1):
        if v:
            failed.append(f'{i}. "{d.quote}" | {d.want}\n' + "\n".join("     " + s for s in d.steps) + f"\n   Result: {v}")
    names = ", ".join(dict.fromkeys(x["name"] for x in made.tree if x["op"] == "new" and x["class"] not in ("Motor6D", "SpecialMesh", "Decal", "UICorner", "WeldConstraint")))[:900]
    reply = ask(DOCTOR.format(wish=made.wish.text, failed="\n".join(failed), names=names, how=HOW, language=GRAMMAR))
    wish, count = bent(made.wish, reply, [i for i, v in enumerate(made.verdicts) if v])
    return replace(checked(wish, made.parts, others, origin), bent=made.bent + count) if count else made


def write(ask, wish, outline="", others=(), origin=(0, 0, 0), rounds=2, news=lambda made: None):
    """One build for the whole list, tried out, and what fails goes back with the exact failure, at most `rounds` times."""
    where = "  This place is not empty. 0, 0, 0 is the middle of a free spot, and there is no spawn pad on it.\n" if any(origin) else ""
    reply = ask(BUILD.format(wish=wish.text, place=place(outline), demands=listed(wish.demands), name=wish.name, origin=where, hints=hints(wish)))
    best = checked(wish, merged((), sections(reply)), others, origin)
    asked = 1
    if best.tree and any(best.verdicts):
        best = examined(ask, best, others, origin)
        asked += 1
        rounds += 1
    if not best.tree:
        rounds += 1                             # a slip of the pen, before anything could be tried
    now = best
    while (any(now.verdicts) or now.faults) and asked <= rounds:
        news(now)
        fresh = asked == rounds and best.tree   # mending did not do it: once more from the start, knowing what went wrong
        if fresh:
            reply = ask(BUILD.format(wish=wish.text, place=place(outline), demands=listed(best.wish.demands), name=wish.name, origin=where, hints=hints(best.wish))
                        + "\n\nAn earlier build failed like this. Do it in another way, so that it can't happen:\n" + told(best))
        else:
            reply = ask(AGAIN.format(faults=told(now), demands=listed(now.wish.demands), code=shown(now.parts), rules=RULES, how=HOW, hints=hints(now.wish)))
        asked += 1
        new = sections(reply)
        if not new:
            continue
        now = replace(checked(best.wish, merged(() if fresh else now.parts, new), others, origin), bent=best.bent)
        if grade(now) >= grade(best):
            best = now
    return replace(best, asked=asked)


def mend(ask, made, others=(), origin=(0, 0, 0)):
    """One more try with failures that only showed in Studio."""
    reply = ask(AGAIN.format(faults=told(made), demands=listed(made.wish.demands), code=shown(made.parts), rules=RULES, how=HOW, hints=hints(made.wish)))
    new = sections(reply)
    return checked(made.wish, merged(made.parts, new), others, origin) if new else None


def changed(ask, old, text, others, strayed, rounds=2):
    """The next version of a build, with only what he named different. Gives it and the names, or None."""
    demands, best, names = old.wish.demands, None, []
    prompt = CHANGE.format(wish=old.wish.text, demands=listed(demands), code=shown(old.parts), words=text, language=GRAMMAR)
    reply, asked = ask(prompt), 0
    while True:
        asked += 1
        wish, names_, wrong = amended(best.wish if best else old.wish, reply, text)
        names = names_ or names
        new = sections(reply)
        now = checked(wish, merged(best.parts if best else old.parts, new), others, old.origin)
        if now.tree and (extra := strayed(old.tree, now.tree, names)):
            wrong.append("he did not name these, so they have to stay exactly as they were: " + ", ".join(extra[:8]))
        now = replace(now, faults=now.faults + tuple(wrong), asked=asked)
        if best is None or grade(now) >= grade(best):
            best = now
        if not any(now.verdicts) and not now.faults or asked > rounds:
            break
        reply = ask(prompt + "\n\nYour answer was tried. Now the code is:\n" + shown(now.parts) + "\n\nand this is wrong:\n" + told(now) + "\nAnswer again in the same form, with only the sections and demands that still have to change.")
    if any("did not name" in f for f in best.faults) or any(best.verdicts):
        return None, names
    return best, names


def amended(wish, reply, text):
    """The list after a correction: his new words replace what they are about, all other demands stay and are checked again."""
    head = reply.split("===")[0].replace("**", "")
    names = [n.strip() for m in re.findall(r"(?m)^\s*NAMES[:\s]\s*(.+)", head) for n in m.split(",")]
    say = re.search(r"(?m)^\s*SAY[:\s]\s*(.+)", head)
    demands, wrong, more = dict(enumerate(wish.demands, 1)), [], []
    for n in re.findall(r"(?m)^\s*DROP\s+(\d+)", head):
        demands.pop(int(n), None)
    for m in re.finditer(r"(?ms)^\s*(DEMAND\s.*?)(?=^\s*DEMAND\s|^\s*DROP\s|\Z)", head):
        first, *rows = [x for x in m[1].splitlines() if x.strip() and not x.strip().startswith("```")]
        if h := HEAD.fullmatch(first):
            d, bad = demand(h[2] or text, h[3], rows)
            wrong += bad
            if h[1] and h[1].isdigit() and int(h[1]) in demands:
                demands[int(h[1])] = d
            else:
                more.append(d)
    out = replace(wish, say=say[1].strip()[:300] if say else text, demands=(*demands.values(), *more), left=())
    said = " ".join(" ".join(d.steps) + " " + d.want for d in out.demands).lower()
    for n in numbers(text):
        if n not in numbers(said):
            wrong.append(f"he said {n:g}, and no demand has it")
    for c in COLORS:
        if re.search(rf"\b{c}\b", text.lower()) and c not in said:
            wrong.append(f"he said {c}, and no demand checks it")
    return out, names, wrong
