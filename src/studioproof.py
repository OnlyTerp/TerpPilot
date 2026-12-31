"""One wish for a Roblox place, proof first. From his sentence alone comes what a player has to see, what must not happen, and a play script
for the stand-in (studioproof.luau). Only then one build is written for all of it and mended until the script passes. A second reader, who
gets his sentence and the log of the play and nothing else, says whether this is what he asked for. All three have to agree."""
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import studiowish as w

VERBS = '''The play script is Luau. It runs beside the game and moves the players. It has only this:
Players. `me` is Player1, a real player with keys and a screen, 5 studs tall, on the spawn pad at 0, 0, 0 and looking towards -z. `local p2 = join()` lets Player2 come into the game (a body without keys or a screen).
  me:touch(x) goes to it and runs into it, or lands on it and stays there · me:stand(x, 3) the same and stays 3 seconds · me:near(x, 6) is set down 6 studs from its edge, facing it · me:walk(x) goes there on his feet, x may be a place too: me:walk(Vector3.new(0, 3, -40)) goes through a gate at -20 · me:go(Vector3.new(0, 3, 0)) is set down there without walking, this one is the spawn pad · me:run(20) runs 20 studs towards -z · me:leave() goes 45 studs away from everything
  me:use(x) uses its ProximityPrompt, ClickDetector or on-screen button · me:press("E") · me:hold("LeftShift") · me:release("LeftShift") · me:jump() · me:doubleJump() · me:climb(x, 2) · me:sit(x) · me:fall(30)
  me:equip(x) · me:swing() uses the tool in his hand · me:attack(x) one hit with his tool · me:unequip() · me:type(x, "text") · me:die() · me:respawn() after me:die(): waits until he is back · me:health(20) sets his health
  Swing, attack and equip need a Tool that stands in THINGS (say whether everybody has it from the start or where it lies).
  me:give("Coins", 10) sets a number that the game keeps for him. Only to reach a state quickly (rich, nearly dead). What he earns by playing is earned by playing. me:give("sky.time", 22) makes it ten in the evening.
  p2 can touch, stand, near, walk, go, leave, use (prompts, clicks), equip, swing, attack, die, give, health, and p2:quit() leaves the game. p2 can press no keys and no screen buttons: whatever hangs on a key is tested with me, and p2 only stands by.
Readings, all about what is there right now. x is a name in quotes from your THINGS, or an instance. If there is no such thing they say false, "" or nil, never an error.
  thing(x) the instance or nil · things(x) the list (Coin means Coin1, Coin2 ...) · count(x) how many can be seen · seen(x) it is there and can be seen (a part, a label on the screen, a trail, an outline) · text(x) all writing on it · screen() all writing on his screen
  color(x, "red") · lit(x) has a light on or glows · sparks(x) particles, trail, beam, fire or smoke are on · playing(x) a sound in it plays now (most last half a second) · heard("Beep") how many times it has begun so far, the best way for sounds: local n = heard("Beep") before the step, afterwards must heard("Beep") == n + 1 and then stays the same · solid(x) · clear(x) how see-through: 0 is not at all, 1 is invisible · hp(x) health of a figure
  pos(x), size(x) are Vector3 · dist(a, b) in studs between middles, a player is good too: dist(me, "Door") · turn(x) its CFrame · shaking() his camera shakes · camera is workspace.CurrentCamera · lighting is game.Lighting
  me:stat("Coins") a number or text the game keeps for him · me:place() · me:feet() how high his feet are · me:speed() his WalkSpeed · me:velocity() how fast he moves now, one number · me:health() · me:dead() · me:held() · me:has("Sword") · me:sparks() on his body · me:sitting()
Checks. Each says in words what is right, and its function returns true as long as that is so. The play goes on when one fails.
  must("the door opens", function() return not solid("Door") end, 3)   it comes true at some moment within 3 seconds (3 if left out). Goes on at once when it is true.
  stays("the door stays shut", function() return solid("Door") end, 2)   it is true the whole time for 2 seconds. This is for everything that must NOT happen: say it the right way round, "no trail while he walks", function() return not seen("Trail") end.
  local flashed = watch(function() return lit("Wall") end)   put it BEFORE the step that causes it. Afterwards must("the wall flashes", flashed): was it so at any moment since then?
  wait(2)
Time goes on while the script checks: each stays and wait takes its seconds, each must until it is true. So for things that run by themselves (a countdown, a flash, a sound, a cutscene) begin a watch for each of them right before the step, and look at them afterwards.
Ordinary Luau is fine: local variables, math, string.find, if, for. Instances have their usual properties: thing("Hint").TextTransparency. Nothing else exists: no services, no print, no require, no changing of the game.'''

PROOF = '''A hobby Roblox maker says out loud what he wants next in his game. You are the tester. Before anybody builds it, you write down what a player has to see, and a play script that finds out by playing. You do not build.
{place}
He says: {wish}

What he talks about and is not in the place yet will be built too, small and real, so that his wish can be seen working in it: "the final door needs a locked sound" means a door with a lock, a key to find, and that sound. The thing he complains about or takes for granted comes along and works as usual.{game}

Think first: what would he do to try it himself, and what would make him say "no, that's not it"? A build that only bears the right names must fail your script.

Answer in exactly this form, nothing else:
NAME one to three words
SAY one short line to him: what he will get, with every number, colour and condition he named
THINGS
Name | what it is and does: part, figure (npc), tool, label or button on the screen, sound, light, trail... with what the builder has to know (where it is, how long, how much, which key)
MUST
1. what a player sees or hears when it works, in order, beginning with what he does (one to four lines)
NOT
1. what must not happen: the other side of each condition, or what he complained about (one to three lines)
=== play
the script

{verbs}

Rules for a good script
- It proves HIS sentence: the cause he named and the effect he named, together. First how it is before, then the cause, then the effect. Not only that things exist.
- Each condition has both sides: with the key it opens, without the key it stays shut and the locked sound plays. "only", "when", "while", "until", "instead of", "before", "after", "faster", "again" each need a check that would catch the opposite. At least one stays.
- "Faster", "longer", "bigger": measure both cases in the script and compare them.
- What happens again and again in his game is played twice: the second hit, the second press, the second try at the locked door. Not what happens once: a chest, a cutscene.
- A second player only if his sentence or the thing itself is about who (his key, only for him, between two): one line that it does not happen to the other. Otherwise leave him out.
- What comes from another cause does not count: walking alone moves him, a sound of a coin is not the sound of the door. Ask for the thing itself: playing("LockedSound").
- Something between two players needs join(). A round, a team, "last one standing": play it with both.
- He can only do what a player can do. Never read the scripts' own numbers when something can be seen instead.
- The smallest thing that is really what he said. Nothing beside it: no coins, reward, sound, glow, camera shake, message, sign, timer, reset or second player, unless he speaks of it or his wish cannot be seen without it. Each extra is one more thing that can go wrong, and he did not ask for it. "Make the chest shake before it opens" is a chest that shakes and then opens, and no more.
- Two to six THINGS, all of them things of his game. Nothing that is there only for the test. One thing, one name.
- Whatever your script needs to know stands in THINGS, exactly: names as in the script, key, seconds, amount. The builder sees THINGS, MUST, NOT and the script. Do not invent more things than needed, nothing just for measuring. Places are at least 14 studs away from the spawn pad and from each other. Ask for no exact place, size, colour or wording that he did not say, unless it stands in THINGS.
- He has one way to swing a tool, and it is fast: "when I swing it fast" is every swing, and standing or walking with it is the other side. Walking counts as running, unless he wants a sprint key.
- Allow a second of slack in every time. Things that he touches react within a moment. After touch he still stands there.
- Sounds: only that the right one plays at the right moment. How it sounds, how it feels and what is pretty can't be tested here.
- Real money, his friends list, saving between visits and pictures from the store can't be had here. Music: a looping built-in sound stands in for his track.
- 8 to 30 lines, four to ten checks.

Example. He says: {example}'''

EXAMPLE = '''the hint at the top should go away once somebody has picked up the key, but only for him
NAME Key Hint
SAY A hint at the top of the screen that goes away for the player who picks up the key, and only for him.
THINGS
Key | a gold key on a pedestal about 20 studs in front of the spawn. Touching it picks it up. It is there for every player: only the one who took it no longer sees it
KeyHint | a label at the top of the screen that says "Find the key". It fades out within a second after this player took the key
KeysFound | a number in the leaderstats of each player, 0 at first, 1 after he took the key
MUST
1. When he comes in, the hint is on his screen and stays there.
2. When he touches the key, it is his and the hint goes away.
NOT
1. The hint does not go away by itself, or because he only walks past the key.
2. It does not go away when somebody else takes the key.
=== play
must("the hint is on the screen", function() return seen("KeyHint") and string.find(text("KeyHint"), "key") end)
me:near("Key", 8)
stays("the hint stays while he has no key", function() return seen("KeyHint") end, 2)
local p2 = join()
p2:touch("Key")
must("the other player has the key", function() return p2:stat("KeysFound") == 1 end)
stays("his hint stays when somebody else took the key", function() return seen("KeyHint") end, 2)
me:touch("Key")
must("he has the key", function() return me:stat("KeysFound") == 1 end)
must("the hint is gone", function() return not seen("KeyHint") end, 3)
stays("the hint does not come back", function() return not seen("KeyHint") end, 2)'''

GAME = '''
He wants a whole small game. It has to be playable from the first moment to the end without help: what a player does first, what he gets for it, what he does with that, how he wins or what goes on. The script plays it through once from start to end the way a player would, with nothing given, and then checks the rules he named, each one. All players start together; somebody who dies comes back and can go on.'''

LUA = '''Answer with sections only, no other text:
=== build
Luau that makes everything there is to see. It runs once, before the game.
=== server Main
A Script. Everything that counts: damage, coins, doors, spawning, rounds.
=== client Main
A LocalScript. Only for keys, camera and what is on the screen. Leave it out if nothing needs it.
(=== module Prices, and "=== server Hit in Sword" for a script inside that tool, are possible too.)

In the build section, and only there, you have:
  make(class, parent, {{properties}}) -> the instance. Parts are anchored and SmoothPlastic unless you say otherwise. parent nil means root.
  root = the folder of this build in workspace. shared = its folder in ReplicatedStorage (RemoteEvents, templates for the client). store = its folder in ServerStorage (templates that the server clones).
  game.StarterGui for ScreenGuis, game.StarterPack for Tools, game.Lighting, game.Teams. Never put anything into workspace itself.
  npc(name, parent, v3(x, y, z) where its feet stand, {{shirt = rgb(), legs = rgb(), skin = rgb(), title = "Shown name", speed = 10, turn = degrees}}) -> a figure with Humanoid and HumanoidRootPart that can walk with Humanoid:MoveTo. Its parts: Torso, Head, Left Arm, Right Arm, Left Leg, Right Leg; joints in Torso: Neck, Left Shoulder, Right Shoulder, Left Hip, Right Hip, and HumanoidRootPart.RootJoint.
  weld(partA, partB), rgb(r, g, b), v3(x, y, z), v2(x, y), cf(x, y, z)
  Ground is at y = 0: a part of height 2 stands at y = 1. The player arrives on a 12 x 12 pad at 0, 0, 0 and looks towards -z. Keep that pad free, put things 14 to 40 studs away, mostly towards -z, side by side with room to walk between them, and nothing that kills or triggers near the pad. The player is 5 studs tall.
{origin}
Scripts begin like this, and find everything from there:
  local build = workspace:WaitForChild("{name}")            -- server and client
  local shared = game:GetService("ReplicatedStorage"):WaitForChild("{name}")   -- only if you put something in shared
Rules for scripts:
  - Every thing exists ONCE, under the name in THINGS. A thing made of several pieces is a Model of that name. The tester finds things only by Name, so no folder, label, sound or number may have the name of another thing. A sound, light or particle emitter that has a name in THINGS gets that name itself.
  - Settings (seconds, amounts, keys) at the top of the script as locals.
  - Take positions from the parts, never write world coordinates into a script.
  - Things that touch: check hit.Parent for a Humanoid and get the player with Players:GetPlayerFromCharacter. Give every trigger its own debounce, per player where several can use it. A character comes back after dying: use CharacterAdded, and do it for the present character too. Handle Players:GetPlayers() as well as PlayerAdded.
  - A thing that he touches, bumps into or walks up to: give it an invisible part around it, 1 stud larger on every side and down to the floor (Transparency = 1, CanCollide = false, Anchored), and connect to the Touched of that. Never only to one inner piece of a Model: he may bump into another piece first.
  - Touched fires for a player's body against an anchored part, but not between two anchored parts, and not again while somebody stands still on the part. For "while he is in it" compare positions of each HumanoidRootPart with the part in a loop every 0.1 seconds.
  - A Cylinder lies along its x axis: a round floor or pillar is Size = v3(height, width, width) with CFrame = cf(x, y, z) * CFrame.Angles(0, 0, math.rad(90)).
  - Anchored parts move with TweenService or CFrame. A loose part needs Anchored = false. A Model is moved with PivotTo.
  - A zone that he walks into (water, a portal, a trigger) has CanCollide = false and is at least 6 studs high. The middle of his HumanoidRootPart is 3 studs above his feet: compare only X and Z with the zone.
  - The server decides, the client shows. Client tells server through a RemoteEvent in shared, and the server checks it again: who sent it, how far away he is, how often. Values that only a LocalScript changes don't count.
  - What moves for everyone is moved by the server. Camera, ScreenGui and keys only on the client. Text on a screen lives in a ScreenGui that the build section makes in game.StarterGui with ResetOnSpawn = false; a LocalScript finds it with player:WaitForChild("PlayerGui"):WaitForChild("ThatGui"). The one in StarterGui is only the template.
  - A Tool is made in game.StarterPack with a Handle part (Anchored = false, CanCollide = false). Each player gets a copy, so its code goes into the tool itself: === server Hit in Sword, local tool = script.Parent, tool.Activated, which the server hears by itself: no RemoteEvent and no FireServer in it. Its other parts are unanchored, stand around the Handle and are welded to it with weld(handle, part).
  - Something to pick up and carry: either a Tool made in root with a Handle part (Anchored = false, CanCollide = true, lying on a table or the ground); whoever walks over the Handle has it in his hand, and earlier tools go into his Backpack. Or a plain part whose Touched hides it and counts it for that player. Never in StarterPack: then everybody has it from the start.
  - Numbers of a player: an IntValue in a Folder named leaderstats in the player, made by the server when he joins.
  - Something that follows a player's body (trail, glow, thing on his back): the server puts it into his Character on CharacterAdded. A Trail needs Attachment0 and Attachment1, two Attachments on the HumanoidRootPart some studs apart; switch Enabled.
  - To move a player's own arm, head or leg (a wave, a nod, a bow): his body is R15 and hangs on Motor6Ds in the limb itself: character.RightUpperArm.RightShoulder, LeftUpperArm.LeftShoulder, RightLowerArm.RightElbow, Head.Neck, UpperTorso.Waist, RightUpperLeg.RightHip and so on. On the server: local rest = joint.C0, then joint.C0 = rest * CFrame.Angles(0, 0, math.rad(150)) in small steps, and rest again at the end. Everybody sees it.
  - A figure (npc) looks at somebody: turn its whole Model with PivotTo(CFrame.lookAt(position, target at the same height)) in a loop every 0.1 seconds while he is near, and back afterwards.
  - To take the camera: camera.CameraType = Enum.CameraType.Scriptable, tween camera.CFrame, then back to Enum.CameraType.Custom. To shake it: humanoid.CameraOffset with small random numbers for a moment, then Vector3.zero.
  - Current calls only: task.wait, task.spawn, task.delay, AssemblyLinearVelocity, workspace:Raycast, Instance.new without a second argument. Not possible: loadstring, _G, HttpService, MarketplaceService, DataStoreService, asset ids, Animations, MeshPart, BrickColor, GetMouse, HingeConstraint.
  - Sounds that exist on every PC: rbxasset://sounds/electronicpingshort.wav (coin, pling, beep), rbxasset://sounds/button.wav (click), rbxasset://sounds/snap.mp3 (snap, clink), rbxasset://sounds/bass.wav (deep boom), rbxasset://sounds/victory.wav, rbxasset://sounds/swordslash.wav, rbxasset://sounds/swoosh.wav, rbxasset://sounds/splat.wav, rbxasset://sounds/hit.wav. No others. A sound that everybody hears is a Sound in a part, played by the server. Put it into something that stays: when its part is destroyed it is cut off.
  - Particles: ParticleEmitter with Texture "rbxasset://textures/particles/sparkles_main.dds", smoke_main.dds or fire_main.dds; :Emit(n) for one burst.
It should look like somebody cared: no plain grey bricks. Three to five colours that go together, fitting materials (Wood, Brick, Slate, Metal, Glass, Neon for what matters, CrackedLava), a frame or base or trim around the main thing, a light where he should look, a sign where it helps (on a post or on the thing, never floating). On screen: rounded corners (UICorner), a dark see-through panel, Font GothamBold, big enough text, sizes in scale or centred with AnchorPoint so that it fits a phone too. What only a keyboard can do needs a button on the screen as well, for phones.
Build what THINGS names and what it stands on, and no scenery beside it: a wish about the screen or his body needs none at all.
Keep it compact: loops for repeated things, short names, hardly any comments. Never make a check pass by a trick: no tampering with his controls, no words shown instead of the effect.'''

BUILD = '''Build this small part of a Roblox game completely, in one go. Nothing of it exists yet but what is named here.
He said: {wish}
{place}
A tester has written down what has to be true, and will play exactly this script. It is the contract: names, keys, seconds and amounts as here.
{proof}

(The script moves the players from outside. me:touch(x) means a player's body really walks into x, me:use(x) triggers its prompt or presses that button, me:give sets the number in his leaderstats. thing(x) finds by Name.)

{lua}

The form and the style, shown with another wish (a bell that rings and lights up for 3 seconds when somebody uses it, and counts on the screen):
{sample}

Now yours, for: {wish}'''

SAMPLE = w.BUILD.split("counts on the screen):\n", 1)[1].split("\n\nNow yours, for:")[0].replace("{{", "{").replace("}}", "}")

MEND = '''He said: {wish}
A tester wrote down what has to be true, and a script that plays it. Somebody built it. It was played, and it is not right yet.
{proof}

This is the whole build now:
{code}

WHAT WENT WRONG
{faults}

WHAT HAPPENED IN THE PLAY, second by second. Lines with > are what the players did, all others what the world did.
{log}

Find the cause first: follow the log up to the failure, look at what was read at that moment, and compare it with the script line and the code. Decide whose fault it is.
  The script's, if a right build would fail there too: a condition the wrong way round (stays needs true while all is well), a moment too late because time went on, a wrong name, a wrong use of its verbs, something he never said.
  The build's, if what he asked for does not happen.
Answer
CAUSE one or two lines, with SCRIPT or BUILD
and the sections that change, each one complete, in the same form (=== build, === server Name ...). To remove a section write its header and nothing under it. No other text.
If it is the script, write the whole script anew under === play, as strict as his sentence, with as many checks. Never make it easier to get through. Do not rewrite a script that is right. If THINGS has to change with it, write all its lines again under === things.
{verbs}

The rules for the build:
{lua}'''

JUDGE = '''A hobby Roblox maker asked for this: {wish}
Before anything was built, a tester wrote down what has to be true:
MUST
{must}
NOT
{nots}

Then it was built and played. You see what stands there and what happened, second by second. Lines with > are what the players did, all others what the world did. Names prove nothing, only what happens.
How to read the log: it is complete. Each change is written once, at the second it happens: movement, light, glow, trail, particles, sound, text, colour, numbers, health, walk speed, camera, sky. What is not mentioned did not change. After a movement or a turn a thing stays as it is then, until the next line about it: a head that "turns, and now faces Player1" goes on facing him. A trail that switched on stays on until it says "switches off"; the camera is the usual one behind the player until it says "led by a script"; a door that is not mentioned stayed as it was. A trail draws itself behind whatever it is on as that moves. On the screen 0, 0 is the top left corner, so a smaller second number is higher up. So "no line about it" means that it did not happen, never that it is unknown.
WHAT STANDS THERE
{scene}

WHAT HAPPENED
{log}

Go through every MUST and every NOT. For each one say whether the log shows it. What he himself did not say (an exact number of seconds, a wording, how it is made) may be different: that is a YES as long as his sentence is fulfilled.
First think it through in a few lines, along the log. Then the answer, one line for each number, also where two say the same ({many}):
MUST 1 | YES | the second and the line of the log that shows it
MUST 2 | NO | what happens instead, and what the build has to do differently
NOT 1 | YES | it does not happen: where in the log that is seen
NOT 2 | NO | the second and the line where it does happen
PLAY | OK
or
PLAY | what the players have to do that they never did, so that one of these could not be seen at all'''

LINES = '''A hobby Roblox maker asked for this: {wish}
A tester wrote a script that plays it, before anything was built. It was played.
{proof}

WHAT HAPPENED IN THE PLAY, second by second. Lines with > are what the players did, all others what the world did.
{log}

Everything he asked for can be found in this log. Still, these lines of the script failed:
{faults}

So the lines are wrong themselves. Go along the log with the clock in mind and find out why: it looks when the thing is already over or has not begun, it is the wrong way round, looks for the wrong name, or measures something else (he was set down there, he still stands on it, the camera follows him).
{verbs}

Write the whole script anew under === play. Change only what is wrong with these lines. Each of them still has to test the same thing, so that a build that does it wrong would fail there. Everything else stays as it is. No other text.'''

READER = '''A hobby Roblox maker asked for this, in his own words:
"{wish}"

Somebody built something and a tester played it. You see only the log of that play: first what stands in the place, then second by second what the players did (lines with >) and what the world did. Names were given by the builder. A name proves nothing: "WaveSpot" need not wave, and a "LockedSound" that plays when the door opens is wrong. Believe only what happens.
How to read the log: it is complete. Each change is written once, at the second it happens: movement, light, glow, trail, particles, sound, text, colour, numbers, health, walk speed, camera, sky. What is not mentioned did not change. After a movement or a turn a thing stays as it is then, until the next line about it: a head that "turns, and now faces Player1" goes on facing him. A trail that switched on stays on until it says "switches off"; the camera is the usual one behind the player until it says "led by a script"; a door that is not mentioned stayed as it was. A trail draws itself behind whatever it is on as that moves. On the screen 0, 0 is the top left corner, so a smaller second number is higher up. So "no line about it" means that it did not happen, never that it is unknown.
{place}
WHAT STANDS THERE
{scene}

WHAT HAPPENED
{log}

Is this what he asked for? Go through his sentence piece by piece:
- each thing he names: is it really there, as that kind of thing and in the role he gives it? (a pad that throws the player is no cannon; a figure that waves is not the player waving; a board in the world is not text on the screen)
- each cause and its effect: does the log show the effect right after the cause, and not without it? That the times fit is the proof. How it works inside (a timer, a check, a condition) is never in a log: do not ask for it.
- each comparison (faster, longer, instead of, before, after, only): does the log show both sides?
- whose it is: does it happen to the player who did it, and not to another? Something marked "(only on Player1's own screen)" is seen by nobody else: fine for his own hints and camera, wrong for what others should see (a wave, a trail, a thing in the world).
- if the log has a second try at something that is used all the time (a button, a locked door, a dash), it has to work again. A chest that opens, a cutscene, a reward: once is right, and that nothing comes a second time is no fault.
- everything in a list of his: each one, not most of them. In a game: can it be played from its beginning to its end by what the players do themselves?
What he takes for granted may be simple. More than he asked for is fine if it does not get in the way. Do not ask for looks, sounds or feelings: a log can't show them, and they are said to him separately. Why he wants it and what people will use it for ("so it feels fair", "so people know when", "for when they meet") is no piece: leave it out. Do not demand a test of every variation; one clear case of each is enough. The players here know one way to walk, which counts as running too, and one way to swing a tool, which is a fast swing. "People", "players", "you" mean whoever plays: shown for Player1 is enough. Player2 is only a body here, without keys and without a screen, so what he would see or press can't be in the log and is no fault.

Answer in this form:
PIECE "his words" | the time and the line of the log that shows it, or: not shown, or: something else happens, namely ...
(one line for each piece)
VERDICT YES
or
VERDICT NO | what is missing or wrong, in one plain line'''

END = r"(?=^\s*=== ?(?:build|server|client|module|play|things)\b|\Z)"
NOTS = re.compile(r"(?i)\b(?:only|unless|when|if|while|until|once|before|after|without|instead|faster|slower|longer|again|every|each|stay\w*|avoid\w*|lock\w*|cooldown)\b")


@dataclass(frozen=True)
class Proof:
    text: str                                   # his sentence
    name: str = ""
    say: str = ""
    things: tuple = ()                          # (name, what it is)
    must: tuple = ()
    nots: tuple = ()
    play: str = ""

    def shown(self):
        return "\n".join(["THINGS", *(f"{n} | {t}" for n, t in self.things), "MUST", *(f"{i}. {x}" for i, x in enumerate(self.must, 1)), "NOT", *(f"{i}. {x}" for i, x in enumerate(self.nots, 1)), "=== play", self.play])


@dataclass(frozen=True)
class Played:
    checks: tuple = ()                          # dicts: ok, text, kind, why
    log: tuple = ()
    scene: tuple = ()
    errors: tuple = ()                          # of the build's scripts
    broken: str = ""                            # the script itself can't run
    seconds: float = 0
    fell: tuple = ()                            # parts that left the world downwards

    @property
    def ok(self):
        return bool(self.checks) and all(c.get("ok") for c in self.checks) and not self.broken


@dataclass(frozen=True)
class Result:
    proof: Proof
    parts: tuple = ()
    tree: tuple = ()
    played: Played = Played()
    faults: tuple = ()
    proven: bool = False                        # a must that is true with the scripts and not without them
    reader: str = ""                            # what the second reader misses. Empty with `agreed`
    agreed: bool = False
    asked: int = 0
    rewritten: int = 0                          # how often the script itself was mended
    notes: tuple = ()                           # how it went, for our own eyes

    @property
    def done(self):
        return self.green and self.agreed

    @property
    def green(self):
        return bool(self.tree) and not self.faults and self.played.ok and self.proven


def understood(text, reply):
    """The tester's answer, and what is wrong with it."""
    reply = reply.replace("**", "")
    head, _, tail = reply.partition("=== play")
    code = re.sub(r"(?m)^\s*```\w*\s*$", "", tail).strip("\n =")
    code = trimmed(code)
    name = re.search(r"(?m)^\s*#*\s*NAME[:\s]\s*(.+)", head)
    say = re.search(r"(?m)^\s*#*\s*SAY[:\s]\s*(.+)", head)
    rows, now = dict(THINGS=[], MUST=[], NOT=[]), None
    for line in head.splitlines():
        if m := re.fullmatch(r"\s*#*\s*(THINGS|MUST|NOT)\s*:?\s*", line):
            now = m[1]
        elif now and line.strip(" `-"):
            rows[now].append(re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", line).strip())
    things = tuple((a.strip(" `\"'"), b.strip()) for a, _, b in (r.partition("|") for r in rows["THINGS"]) if b.strip())
    proof = Proof(text, " ".join(re.findall(r"[A-Za-z0-9]+", name[1])[:4])[:32] if name else "New Part", say[1].strip()[:300] if say else text, things, tuple(rows["MUST"]), tuple(rows["NOT"]), code)
    return proof, wrongs(proof)


def named(proof):
    """The names in the script."""
    return [n for n in dict.fromkeys(re.findall(r"""(?:\b(?:touch|stand|near|walk|use|sit|climb|equip|attack|type|thing|things|count|seen|text|color|lit|sparks|playing|heard|solid|open|pos|size|clear|turn|hp)\(\s*|\bdist\([^()"]*?|\bdist\("\w+",\s*)["']([A-Za-z]\w*)["']""", proof.play)) if not re.fullmatch(r"(?i)player\d*|baseplate|spawnlocation", n)]


def missing_names(proof):
    names = {n.casefold() for n, _ in proof.things}
    return [n for n in named(proof) if n.casefold() not in names and re.sub(r"\d+$", "", n.casefold()) not in names and re.sub(r"s$", "", n.casefold()) not in names and not any(re.sub(r"\d+$", "", x) == n.casefold() for x in names)]


EXTRAS = {"coins or points": (r"\b(?:coins?|points?|scores?|money|cash|gold pieces|gems?)\b", r"coin|point|scor|money|cash|gold|gem|buy|sell|shop|price|cost|earn|spend|pay|tycoon|board|collect"),
          "a camera shake": (r"\bcamera shakes?\b|\bshaking\(\)|\bscreen shakes?\b", r"camera|screen|shak|quake|rumbl|stomp"),
          "a sound": (r"\bsounds?\b|\bheard\(|\bplaying\(", r"sound|noise|music|song|hear|play|beep|ping|clink|click|creak|hum|roar|bang|boom|ring|bell|chime|whoosh|audio|loud|quiet|voice|sing|splash|thud|drum|horn|alarm|crack|growl|howl|jingle|squeak|squish|rustl|tick"),
          "another player": (r"\bjoin\(\)", r"player|people|friend|someone|somebody|everyone|everybody|anyone|they|team|tag|other|only|each|who|key|enem|multiplayer|pvp|together|own|round|race|win"),
          "a light or glow": (r"\blit\(", r"glow|light|lamp|bright|shin|neon|flash|dark|night|torch|fire|lit|warn|highlight|spark|magic|beam|laser|lantern")}


def wrongs(proof):
    wrong = []
    if not proof.play:
        return ["there is no === play section"]
    if not proof.things:
        wrong.append("THINGS is missing: Name | what it is")
    lost = missing_names(proof)
    if lost:
        wrong.append("the script looks for " + ", ".join(lost[:6]) + ", and THINGS does not have it: the builder would not know")
    if re.search(r":(?:swing|attack|equip)\(", proof.play) and not any(re.search(r"(?i)\btools?\b|sword|pickaxe|hammer|gun|wand|axe|bow", n + " " + t) for n, t in proof.things):
        wrong.append("the script uses a tool, and THINGS has none: say what the player holds and where he gets it")
    if re.search(r"\bor true\b|function\(\) return true end", proof.play):
        wrong.append("a check that is always true checks nothing (or true)")
    if "join()" not in proof.play and any(re.search(r"(?i)\bplayer ?2|\bp2\b|(?:an|the)other player|somebody else|someone else|other players", x) for x in (*proof.must, *proof.nots)):
        wrong.append("MUST or NOT speaks of another player, and the script never lets one in with join(). Play it, or leave it out if his sentence is not about that")
    if more := [name for name, (has, said) in EXTRAS.items() if re.search(rf"(?i){has}", " ".join(proof.must) + "\n" + proof.play) and not re.search(rf"(?i){said}", proof.text)]:
        wrong.append("he never spoke of " + " or ".join(more) + ". Leave that out everywhere: THINGS, MUST, NOT and script")
    if "must(" not in proof.play:
        wrong.append("the script has no must")
    if "stays(" not in proof.play and NOTS.search(proof.text):
        wrong.append("he named a condition, and the script has no stays: check the other side as well")
    return wrong


def program():
    return w.source("studiojudge").split("local function ran()")[0] + w.source("studioproof")


def played(proof, trees, *, soft=False, seconds=45, life=None):
    ops = [[x | dict(source=w.guarded(x["source"])) if x.get("source") else x for x in t] for t in trees]
    got = w.rehearse(dict(mode="play", name=proof.name, trees=ops, writer=w.source("studioput"), judge=program(), demand=[], play=w.guarded(proof.play), soft=soft or None, life=life, limit=330), seconds)
    if got.get("bad"):
        return Played(errors=(got["bad"],))
    rows = got.get("lines") or got.get("partial") or {}
    rows = rows if isinstance(rows, dict) else {}
    checks = [c for c in rows.get("checks") or () if isinstance(c, dict)]
    broken = next((c["why"] for c in checks if c.get("broken")), "")
    if got.get("stopped"):
        checks.append(dict(ok=False, text="the play", why=str(got["stopped"])[:300]))
    log = sorted((x for x in rows.get("log") or () if len(x) > 1), key=lambda x: (x[0], x[2] if len(x) > 2 else 0))
    return Played(tuple(checks), tuple((x[0], x[1]) for x in log), tuple(map(tuple, rows.get("scene") or ())), tuple(got.get("errors") or ()), broken, got.get("seconds") or 0, tuple(rows.get("fell") or ()))


def story(p, most=130):
    """The log as text. Equal things at the same moment are one line."""
    rows, again = [], {}
    for t, text in p.log:
        key = re.sub(r"\d+(?:\.\d+)?|\([^)]*\)", "#", text) if not text.startswith(">") else None
        if key and key in again and t - again[key][0] < .15:
            again[key][1][2] += 1
            continue
        row = [t, text, 1]
        rows.append(row)
        if key:
            again[key] = (t, row)
    kind = lambda text: re.sub(r"\d+(?:\.\d+)?|\([^)]*\)", "#", text)
    last = {kind(text): i for i, (_, text, _) in enumerate(rows)}
    seen, out = {}, []
    for i, (t, text, n) in enumerate(rows):     # what comes round again and again is told six times, then only the last time
        key = kind(text)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] <= 6 or i == last[key] or re.search(r"health [\d.]+ -> 0\b", text):
            out.append(f"{t:5.1f}  {text}" + (f" (and {n - 1} more like it)" if n > 1 else "") + (" (it went on like that until here)" if seen[key] > 7 and i == last[key] else ""))
        elif seen[key] == 7:
            out.append(f"{t:5.1f}  {text} (this goes on like that)")
    if len(out) > most:
        out = out[:most // 3] + [f"  ... {len(out) - most} lines left out ..."] + out[-(most - most // 3):]
    return "\n".join(out) or "(nothing happened)"


def standing(p, most=60):
    rows = {}
    for name, what in p.scene:
        key = re.sub(r"\d+", "", name), re.sub(r"\([^)]*\)", "", what)
        rows.setdefault(key, []).append(f"{name}: {what}")
    out = [v[0] + (f" (and {len(v) - 1} more like it)" if len(v) > 1 else "") for v in rows.values()]
    return "\n".join(sorted(out)[:most] + ([f"... and {len(out) - most} more"] if len(out) > most else [])) or "(nothing but the baseplate)"


def outcome(p, short=False):
    rows = [f'- the script broke off: {p.broken}'] if p.broken else []
    good = [c["text"] for c in p.checks if c.get("ok")]
    rows += [f'- at {c.get("at", "?")} s: {c.get("kind") or "step"} "{c["text"]}" failed: {c.get("why")}' for c in p.checks if not c.get("ok") and not c.get("broken")]
    rows += [f"- script error: {e}" for e in p.errors]
    if good and not short:
        rows.append("- passed before that: " + "; ".join(good))
    return rows


class Trial:
    """One version of build and script, put up and played, with the controls that a green one has to survive."""

    def __init__(self, others=(), origin=(0, 0, 0)):
        self.others, self.origin = list(others), origin

    def run(self, proof, parts):
        """-> tree, Played, faults, and whether a must is true here that is not without the scripts"""
        wish = w.Wish(proof.text, proof.name)
        r = w.Rehearsal(wish, parts, self.others, self.origin)
        tree, wrong = r.tree()
        if not tree:
            return (), Played(), tuple(wrong), False
        have = {x["name"].casefold() for x in tree if x["op"] == "new"} | {m.casefold() for _, code in parts for m in re.findall(r"\"(\w+)\"", code)}
        if absent := [n for n in named(proof) if not any(h == n.casefold() or re.sub(r"\d+$", "", h) == re.sub(r"\d+$", "", n.casefold()) for h in have)]:
            return tree, Played(), (*wrong, *(f'nothing in the build is called {n}, and the script looks for it' + (f" (you called something {like})" if (like := next((x["name"] for x in tree if n.casefold() in x["name"].casefold()), "")) else "") for n in absent)), False
        with ThreadPoolExecutor(3) as pool:
            idle = pool.submit(w.rehearse, dict(mode="idle", name=proof.name, trees=[*self.guarded(self.others), *self.guarded([tree])], writer=w.source("studioput")))
            got = pool.submit(played, proof, [*self.others, tree], soft=True)
            bare = [x | dict(source="") if x.get("source") else x for x in tree]
            scripted = any(x.get("source") for x in tree)
            dead = pool.submit(played, proof, [*self.others, bare], soft=True) if scripted else None
            idle, got, dead = idle.result(), got.result(), dead and dead.result()
        faults = list(wrong) + ([idle["bad"]] if idle.get("bad") else [])
        if not idle.get("bad"):
            faults += [f"script error: {e}" for e in idle.get("errors") or () if e not in got.errors]
            faults += [f"{x} falls down by itself. Anchor it or weld it to something that is" for x in dict.fromkeys(idle.get("fell") or ()) if not self.loose(proof, x)]
            faults += [f"{x} is partly outside the screen" for x in idle.get("off") or ()] + [f"{x} has no size on the screen" for x in idle.get("blank") or ()]
            if not idle.get("alive"):
                faults.append("the player dies without doing anything")
        faults += [f"{x} falls out of the world during the play. Weld it to what it belongs to (a tool's parts to its Handle), or anchor it" for x in got.fell if not self.loose(proof, x)]
        faults += [f"script error: {e}" for e in got.errors]
        still = {c["text"] for c in dead.checks if c.get("ok")} if dead else set()
        proven = any(c.get("ok") and c.get("kind") == "must" and c["text"] not in still for c in got.checks)
        if any(c.get("ok") for c in got.checks) and not got.errors and not got.broken and scripted:
            faults += self.again(proof, tree, got)
        return tree, got, tuple(dict.fromkeys(faults))[:8], proven

    def again(self, proof, tree, first):
        """The same play after he died and came back, with somebody who came and left. What fails only there, and not merely because it is later, is a fault."""
        good = {c["text"] for c in first.checks if c.get("ok")}
        lost = lambda p: [c["text"] for c in p.checks if not c.get("ok") and c["text"] in good]
        second = played(proof, [*self.others, tree], soft=True, life="second")
        gone = lost(second)
        if gone:
            late = set(lost(played(proof, [*self.others, tree], soft=True, life=max(8, second.seconds - first.seconds))))
            gone = [x for x in gone if x not in late]
        rows = [f'it no longer works after he died and came back: "{x}"' for x in gone[:3]]
        return rows + [f"script error after a player died or left: {e}" for e in second.errors if e not in first.errors][:2]

    @staticmethod
    def guarded(trees):
        return [[x | dict(source=w.guarded(x["source"])) if x.get("source") else x for x in t] for t in trees]

    @staticmethod
    def loose(proof, name):
        bare = re.sub(r"\d+$", "", name).casefold()
        return any(bare in t.casefold() and re.search(r"(?i)\b(?:fall|drop|roll|loose|thrown?|ball|physics|debris)", t) for n, d in proof.things for t in (n + " " + d,))


def sound(proof, others=()):
    """Is it a script at all, and is it red where nothing is built? Runs to the end whatever fails."""
    got = played(proof, list(others), soft=True)
    if got.broken and re.search(r"attempt to (?:compare|perform arithmetic|index|get length|concatenate|iterate)", got.broken):
        return []                               # it reckons with a thing that is not there yet: red enough
    if got.broken:
        return [f"the script can't run: {got.broken}"]
    musts = [c for c in got.checks if c.get("kind") == "must"]
    if not musts:
        return ["the script came to no must at all"]
    if all(c["ok"] for c in musts):
        return ["every must is already true in the empty place"]
    return []


def tested(ask, text, outline="", others=(), game=False):
    """His sentence as a proof. -> Proof, questions, what stays wrong."""
    prompt = PROOF.format(place=w.place(outline), wish=text, game=GAME if game else "", verbs=VERBS, example=EXAMPLE)
    prompt += f"\n\nNow yours. He says: {text}"
    proof, wrong = understood(text, ask(prompt))
    wrong = wrong or sound(proof, others)
    asked = 1
    while wrong and asked < 3:
        again, still = understood(text, ask(prompt + "\n\nYour answer was:\n" + "\n".join([f"NAME {proof.name}", f"SAY {proof.say}", proof.shown()]) + "\n\nWrong with it:\n" + "\n".join("- " + x for x in wrong) + "\nWrite the whole answer again, in the same form."))
        asked += 1
        still = still or sound(again, others)
        if len(still) <= len(wrong):
            proof, wrong = again, still
    return proof, asked, wrong


def trimmed(code):
    """The script without the prose that sometimes follows it."""
    rows = code.strip("\n").splitlines()
    while rows and re.match(r"\s*(?:-{3,}|#{1,}|\*|[A-Z][a-z]+:?(?: [^\s()=]+){3,}|\(\w+ \w+)", rows[-1]) or rows and not rows[-1].strip():
        rows.pop()
    return "\n".join(rows)


def rewritten(proof, reply, others, strict=False):
    """The script that came with a mend. It may be other, not weaker: as many musts and nevers, no lost words, and red in the empty place."""
    m = re.search(rf"(?ms)^\s*=== ?play\s*$(.*?){END}", reply)
    if not m:
        return proof, ""
    new = replace(proof, play=trimmed(re.sub(r"(?m)^\s*```\w*\s*$", "", m[1])))
    if t := re.search(rf"(?ms)^\s*=== ?things\s*$(.*?){END}", reply):
        rows = [r.partition("|") for r in t[1].splitlines() if "|" in r]
        new = replace(new, things=tuple((re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", a).strip(" `\"'"), b.strip()) for a, _, b in rows) or new.things)
    count = lambda p, word: len(re.findall(rf"\b{word}\(", p.play))
    if not new.play or new.play == proof.play:
        return proof, ""
    if not count(new, "must") or count(proof, "stays") and not count(new, "stays") or 2 * (count(new, "must") + count(new, "stays")) < count(proof, "must") + count(proof, "stays"):
        return proof, "your new script had far fewer checks, so the old one stays"
    if strict and count(new, "must") + count(new, "stays") < count(proof, "must") + count(proof, "stays") or strict and count(new, "stays") < count(proof, "stays"):
        return proof, "the mended script had fewer lines, so the old one stays"
    if more := missing_names(new):
        new = replace(new, things=new.things + tuple((n, "the script looks for it, so it has to be there under this name") for n in more))
    if bad := wrongs(new) + sound(new, others):
        return proof, "your new script was not taken: " + bad[0]
    return new, ""


def read_by_another(ask, proof, p, outline=""):
    """The second reader: his sentence and the log, nothing of what was promised. -> agreed, what is missing"""
    reply = ask(READER.format(wish=proof.text, place="What stood there before: " + outline if outline else "", scene=standing(p), log=story(p, 170))).replace("**", "")
    m = re.findall(r"(?m)^\s*#*\s*VERDICT[:\s]*\b(YES|NO)\b[\s|:.-]*(.*)", reply)
    open_ = [x.strip()[:300] for x in re.findall(r"(?m)^\s*-?\s*PIECE\s*(.+)", reply) if re.search(r"(?i)\|\s*(?:not shown|something else)", x) and not re.search(r"(?i)\b(?:no|not a|not by itself a) fault\b", x)]
    if m and m[-1][0] == "YES" and not open_:
        return True, ""
    return False, (m[-1][1].strip() if m and m[-1][0] == "NO" and m[-1][1].strip() else "; ".join(open_) or "the reader gave no clear yes")[:500]


def tidy(found):
    """A section that only says "(no change)" is no section, and a remark after the code is no code."""
    said = re.compile(r"(?is)\W*(?:\w+ ){0,4}?(?:no changes?|unchanged|same|not changed|nothing)\b.*")
    found = {k: v and ("" if len(v) < 160 and said.fullmatch(v.strip()) or not re.search(r"[=(]|^\s*--", v) else trimmed(v)) for k, v in found.items()}
    return {k: v and equipped(k[0], v) for k, v in found.items() if v or v is None}


MAKE = '''local function make(class, parent, props)
    local x = Instance.new(class)
    if x:IsA("BasePart") then x.Anchored = true end
    for key, value in props or {} do x[key] = value end
    x.Parent = parent
    return x
end
'''


def equipped(kind, code):
    """A script that uses make like the build section gets one of its own, and the services that it forgot to fetch."""
    if kind == "build":
        return code
    plain = " ".join(t for t, _ in w.tokens(code) if t[0] not in "\"'`[")
    for name in sorted(w.SERVICES - {"Workspace"}):
        if re.search(rf"(?<![.:] )\b{name}\b (?=[.:])", plain) and not re.search(rf"\blocal [\w, ]*\b{name}\b", plain):
            code = f'local {name} = game:GetService("{name}")\n' + code
    if not re.search(r"(?<![\w.:])make\(", code) or re.search(r"function\s+make\b|\bmake\s*=", code):
        return code
    return MAKE + code


def score(x):
    return x.agreed, x.green, bool(x.tree), sum(1 for c in x.played.checks if c.get("ok")) - 2 * len(x.faults) - 5 * bool(x.played.broken)


def made(ask, text, outline="", others=(), origin=(0, 0, 0), game=False, tries=2, news=lambda x: None, first=None, taken=()):
    """The whole way for one wish. A second try begins with a new proof: a first one that led nowhere is not mended for ever."""
    best = None
    for n in range(tries):
        now = attempt(ask if not n else lambda q: ask(q + "\n\n(Somebody tried before and got stuck: " + (best.reader or "; ".join([*outcome(best.played)[:1], *best.faults[:1]]) or "no build")[:300] + ". Do it in a simpler, sturdier way.)"),
                      text, outline, others, origin, game, news=news, first=first if not n else None, taken=taken)
        if best is not None:
            now = replace(now, asked=now.asked + best.asked, notes=best.notes + ("SECOND TRY",) + now.notes)
        if best is None or score(now) >= score(best):
            best = now
        else:
            best = replace(best, asked=now.asked, notes=now.notes)
        if best.done:
            break
    return best


def judged(ask, proof, p):
    """Are his MUSTs and NOTs in the log? Asked when a line of the script failed, without saying so. -> what is missing, what the play leaves out"""
    lines = [c["text"] for c in p.checks if c.get("kind") == "must"]          # the script's own lines too, those that failed among the others
    musts = (*proof.must, *(x for x in dict.fromkeys(lines) if x not in proof.must))
    count = lambda rows: "\n".join(f"{i}. {x}" for i, x in enumerate(rows, 1)) or "(nothing)"
    reply = ask(JUDGE.format(wish=proof.text, must=count(musts), nots=count(proof.nots), many=f"MUST 1 to {len(musts)}, NOT 1 to {len(proof.nots)}", scene=standing(p), log=story(p, 150))).replace("**", "")
    said = {(m[0], int(m[1])): (m[2], m[3].strip()) for m in re.findall(r"(?mi)^\W*(MUST|NOT)\s*(\d+)\s*\|\s*(YES|NO)\b[\s|]*(.*)", reply)}
    missing = []
    for kind, rows in (("MUST", musts), ("NOT", proof.nots)):
        for i, x in enumerate(rows, 1):
            got = said.get((kind, i))
            if not got or got[0].upper() != "YES":
                missing.append(f"{'This does not happen' if kind == 'MUST' else 'This must not happen, and it does'}: {x} | {got[1] if got else 'not shown'}")
    play = re.search(r"(?m)^\W*PLAY\s*\|\s*(.+)", reply)
    return missing, play[1].strip()[:400] if play and not re.match(r"(?i)\W*ok\b", play[1]) else ""


def weighed(ask, now, outline=""):
    """What a played version is worth. A line of the script that failed is never forgiven: somebody who does not know that it failed looks for every
    MUST and NOT in the log, and if all of them are there the line itself is mended and played again. When all lines hold, the second reader decides.
    -> the result, what is missing, what the play leaves out, whether the script's own lines are at fault"""
    got = now.played
    if not now.tree or now.faults or got.broken or not got.checks:
        return now, [], "", False
    if not got.ok:
        missing, play = judged(ask, now.proof, got)
        return replace(now, asked=now.asked + 1), [f"- {x}" for x in missing], play, not missing and not play
    if now.green:
        agreed, short = read_by_another(ask, now.proof, got, outline)
        now = replace(now, agreed=agreed, reader=short, asked=now.asked + 1)
    return now, [], "", False


def attempt(ask, text, outline, others, origin, game, rounds=5, news=lambda x: None, first=None, taken=()):
    proof, asked, wrong = first or tested(ask, text, outline, others, game)
    name, n = proof.name, 2
    while proof.name in taken:
        proof, n = replace(proof, name=f"{name} {n}"), n + 1
    notes = [f"proof after {asked}"] + wrong
    if not proof.play or not proof.things:
        return Result(proof, faults=tuple(wrong), asked=asked, notes=tuple(notes))
    where = "  This place is not empty. 0, 0, 0 is the middle of a free spot, and there is no spawn pad on it.\n" if any(origin) else ""
    lua = LUA.format(origin=where, name=proof.name)
    reply = ask(BUILD.format(wish=text, place=w.place(outline), proof=proof.shown(), lua=lua, sample=SAMPLE))
    asked += 1
    trial, parts, best, scripts = Trial(others, origin), w.merged((), tidy(w.sections(reply))), None, 0
    lines = 0
    for turn in range(rounds + 1):
        tree, got, faults, proven = trial.run(proof, parts)
        now = Result(proof, parts, tree, got, faults, proven, asked=asked, rewritten=scripts)
        now, bad, play, wrong_lines = weighed(ask, now, outline)
        asked = now.asked
        now = replace(now, asked=asked)
        notes.append(f"round {turn}: " + ("DONE" if now.done else f"reader: {now.reader}" if now.green else "; ".join([*bad[:3], *([f"PLAY {play}"] if play else [])] or [*outcome(got)[:3], *faults[:2]]))[:500])
        if best is None or score(now) >= score(best):
            best = now
        if now.done or turn == rounds:
            break
        news(now)
        if wrong_lines and lines < 4:            # the build does it, so it is the script's turn
            lines += 1
            fresh, why = rewritten(proof, ask(LINES.format(wish=text, proof=proof.shown(), log=story(got, 130), faults="\n".join(outcome(got, short=True)), verbs=VERBS)), others, strict=True)
            asked += 1
            notes.append("script lines mended" + (f": {why}" if why else ""))
            if fresh is not proof:
                proof, scripts = fresh, scripts + 1
                continue
        bad += outcome(got, short=bool(bad)) + [f"- {f}" for f in faults if not f.startswith("script error")]
        if now.reader:
            bad = ["- Somebody who knows only his sentence and the log below says this is not it yet: " + now.reader,
                   "- Change the build so that it really does what he asked for. If the players have to do more to show it, write the whole script anew under === play."]
        if tree and not bad and not proven:
            bad.append("- Every must of the script is also true when the build has no scripts at all, so it proves nothing. Write it anew under === play: it has to play the behaviour he asked for")
        if play:
            bad.append("- The play leaves something out: " + play + ". Write the whole script anew under === play so that the players do this too.")
        prompt = MEND.format(wish=text, proof=proof.shown(), code=w.shown(parts), faults="\n".join(bad), log=story(got, 110) if got.log else "(it was not played)", verbs=VERBS, lua=lua)
        if turn >= 2:
            prompt += "\n\nEarlier tries failed too:\n" + "\n".join(notes[-3:-1]) + "\nThe same repair again will not do. Look for another cause, or do it in another way."
        reply = ask(prompt)
        asked += 1
        fresh, why = rewritten(proof, reply, others)
        scripts += fresh is not proof
        proof = fresh
        if why:
            notes.append(why)
        new = tidy(w.sections(re.sub(rf"(?ms)^\s*=== ?(?:play|things)\s*$.*?{END}", "", reply)))
        if new:
            parts = w.merged(parts, new)
    return replace(best, asked=asked, rewritten=scripts, notes=tuple(notes))


CHANGE = '''This part of a Roblox game stands in his place. He said at first: {wish}
What has to be true, and the script that plays it:
{proof}

Its code:
{code}

Now he says: {words}
Change only what he names. Everything else stays exactly as it is: names, places, sizes, colours, texts, behaviour, and the lines of the script that test it.

Answer in this form, no other text:
SAY one short plain line to him: what changes
NAMES the things that this touches, with commas (their names)
THINGS, MUST and NOT as above, whole, with the change in them
=== play
the whole script. A line that his change does not touch stays word for word. What he wants now gets its own lines, with both sides.
=== build, === server Name ...
only the sections that change, each one complete

{verbs}

The rules for the build:
{lua}'''


def changed(ask, old, words, others, strayed, rounds=4):
    """The next version, with only what he named different. The script that came with the build is played again: what was true and is not any more is told him.
    -> the new Made or None, the names it touches, the old lines that no longer hold"""
    was = old.proof
    lua = LUA.format(origin="", name=was.proof.name)
    prompt = CHANGE.format(wish=was.proof.text, proof=was.proof.shown(), code=w.shown(old.parts), words=words, verbs=VERBS, lua=lua)
    trial, reply, names = Trial(others, old.origin), ask(prompt), []
    for turn in range(rounds):
        names = [n.strip() for m in re.findall(r"(?m)^\s*NAMES[:\s]\s*(.+)", reply) for n in m.split(",") if n.strip()] or names
        head, _, rest = reply.partition("=== play")
        cut = re.search(r"(?m)^\s*=== ?(?:build|server|client|module)\b", rest)
        proof, wrong = understood(was.proof.text + ". " + words, f"NAME {was.proof.name}\n{head}=== play{rest[:cut.start()] if cut else rest}")
        proof = replace(proof, name=was.proof.name, things=proof.things or was.proof.things)
        wrong = wrong or sound(proof, others)
        parts = w.merged(old.parts, tidy(w.sections(re.sub(rf"(?ms)^\s*=== ?(?:play|things)\s*$.*?{END}", "", reply))))
        now = Result(proof, parts)
        if not wrong:
            tree, got, faults, proven = trial.run(proof, parts)
            if tree and (extra := strayed(old.tree, tree, names)):
                faults += ("he did not name these, so they have to stay exactly as they were: " + ", ".join(extra[:8]),)
            now, missing, play, _ = weighed(ask, Result(proof, parts, tree, got, faults, proven))
            if now.done:
                again = played(was.proof, [*others, tree], soft=True)
                kept = {c["text"] for c in got.checks if c.get("ok")}
                lost = tuple(c["text"] for c in again.checks if not c.get("ok") and c.get("kind") and c["text"] not in kept)
                return as_made(now, old.origin), names, lost
            wrong = [*missing, *([play] if play else []), *faults, *([now.reader] if now.reader else []), *outcome(got, short=True)]
        if turn < rounds - 1:
            reply = ask(prompt + "\n\nYour answer was:\n" + reply + "\n\nIt was tried, and this is wrong:\n" + "\n".join("- " + x.lstrip("- ") for x in wrong[:8])
                        + ("\nWHAT HAPPENED\n" + story(now.played, 80) if now.played.log else "") + "\nAnswer again in the same form.")
    return None, names, ()


def as_made(x, origin=(0, 0, 0)):
    """As the rest of the program knows a build."""
    return w.Made(w.Wish(x.proof.text, x.proof.name, x.proof.say), x.parts, x.tree, faults=x.faults, asked=x.asked, origin=origin, proof=x)


def short(x):
    """What is not right yet, in one line."""
    bad = [c["text"] for c in x.played.checks if not c.get("ok") and c.get("kind")]
    return (x.reader or "; ".join(bad[:2]) or "; ".join(x.faults[:2]) or "the play did not come to its end").rstrip(".") + "."


def report(x):
    """What he hears. Never more than the log can show."""
    rows = [f"{x.proof.name} is in the place."]
    if x.done:
        n = sum(1 for c in x.played.checks if c.get("ok"))
        rows.append(f"It works: played in a rehearsal on this PC, {n} checks, not in Studio yet. Press Play to see it. Look at the colours, the sound and the feel yourself.")
    else:
        rows.append("It is not finished: " + short(x))
    rows.append("The scripts are yours, in ServerScriptService, with their settings at the top.")
    return " ".join(rows)
