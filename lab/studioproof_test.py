"""One wish for Roblox, proof first (studioproof.py): the play host, its log, the controls, and who may say "done". Needs luau, see TERPPILOT_LUAU.
The brain in here is the kindest one there could be: it says yes to everything. What is wrong must come out all the same."""
from here import ROOT
import os
import re
import sys
import unittest

sys.path.insert(0, ROOT)
import studioproof as p
import studiowish as w

WISH = "the final door needs a locked sound that plays when you try it without the key"
DOOR = p.Proof(WISH, "Locked Door", "A door", (("Key", "a gold key to touch"), ("FinalDoor", "a door"), ("LockedSound", "a sound in the door")),
               ("Without the key the locked sound plays, each time.", "With the key the door opens."), ("The door does not open without the key.", "No locked sound with the key."), '''
local first = watch(function() return playing("LockedSound") end)
me:touch("FinalDoor")
must("the locked sound plays", first)
stays("the door stays shut", function() return solid("FinalDoor") end, 1)
me:leave()
wait(2)
local again = watch(function() return playing("LockedSound") end)
me:touch("FinalDoor")
must("the locked sound plays the second time", again)
local p2 = join()
p2:touch("Key")
me:leave()
wait(2)
me:touch("FinalDoor")
stays("the other one's key does not open it for him", function() return solid("FinalDoor") end, 1)
me:touch("Key")
me:leave()
wait(2)
local wrong = watch(function() return playing("LockedSound") end)
me:touch("FinalDoor")
must("the door opens with the key", function() return not solid("FinalDoor") end)
stays("no locked sound with the key", function() return not wrong() end, 1)''')
BUILD = '''=== build
make("Part", root, {Name = "Key", Size = v3(3, 1, 3), Position = v3(-12, .5, -16), Color = rgb(230, 180, 60), Material = "Metal"})
local door = make("Part", root, {Name = "FinalDoor", Size = v3(8, 10, 1), Position = v3(0, 5, -26), Color = rgb(110, 70, 40), Material = "Wood"})
make("Sound", door, {Name = "LockedSound", SoundId = "rbxasset://sounds/snap.mp3"})
=== server Main
local build = workspace:WaitForChild("Locked Door")
local Players = game:GetService("Players")
local has, last = {}, {}
local function who(hit) return Players:GetPlayerFromCharacter(hit.Parent) end
build.Key.Touched:Connect(function(hit)
    local player = who(hit)
    if player then has[player] = true end
end)
build.FinalDoor.Touched:Connect(function(hit)
    local player = who(hit)
    if not player or last[player] and time() - last[player] < 1 then return end
    last[player] = time()
    if has[player] then
        build.FinalDoor.CanCollide = false
        build.FinalDoor.Transparency = .7
    else
        build.FinalDoor.LockedSound:Play()
    end
end)
Players.PlayerRemoving:Connect(function(player) has[player], last[player] = nil, nil end)
'''
BROKEN = {
    "the sound when it opens, not when it is locked": [("        build.FinalDoor.CanCollide = false\n", "        build.FinalDoor.CanCollide = false\n        build.FinalDoor.LockedSound:Play()\n"), ("    else\n        build.FinalDoor.LockedSound:Play()\n", "")],
    "opens for everybody": [("if has[player] then", "if true then")],
    "for the wrong player": [("if player then has[player] = true end", "if player then for _, x in Players:GetPlayers() do has[x] = true end end")],
}


def built(code):
    return w.merged((), w.sections(code))


class Kind:
    """Says yes to everything, and keeps what it was asked."""
    def __init__(self, proof, no="nothing"):
        self.proof, self.asked, self.no = proof, [], no

    def __call__(self, prompt):
        self.asked.append(prompt)
        if "Go through every MUST" in prompt:
            return "\n".join([f"MUST {i} | {'NO' if self.no in line else 'YES'} | 1.0" for i, line in re.findall(r"(?m)^(\d+)\. (.*)", prompt.split("\nMUST\n")[1].split("\nNOT\n")[0])] + [f"NOT {i} | YES | never" for i in range(1, len(self.proof.nots) + 1)] + ["PLAY | OK"])
        return 'PIECE "all" | 1.0\nVERDICT YES'


def end(proof, code, no="nothing"):
    """The whole judgement of one build, with the kindest brain."""
    tree, got, faults, proven = p.Trial().run(proof, built(code))
    ask = Kind(proof, no)
    return (*p.weighed(ask, p.Result(proof, built(code), tree, got, faults, proven)), ask)


@unittest.skipUnless(os.environ.get("TERPPILOT_LUAU"), "TERPPILOT_LUAU is not set")
class Proofs(unittest.TestCase):
    def test_a_right_build_is_done(self):
        now, *_ = end(DOOR, BUILD)
        self.assertEqual([], [c for c in now.played.checks if not c["ok"]])
        self.assertTrue(now.done, now.faults)

    def test_no_broken_build_is_done_whatever_the_brain_says(self):
        for name, pairs in BROKEN.items():
            with self.subTest(name):
                code = BUILD
                for a, b in pairs:
                    self.assertIn(a, code)
                    code = code.replace(a, b)
                now, *_ = end(DOOR, code)
                self.assertFalse(now.done, name)

    def test_the_judge_is_asked_about_the_very_line_that_failed(self):
        code = BUILD.replace("        build.FinalDoor.LockedSound:Play()\n", "        if not last.once then last.once = true build.FinalDoor.LockedSound:Play() end\n")
        now, missing, *_ = end(DOOR, code, no="the second time")
        self.assertFalse(now.done)
        late = BUILD.replace("        build.FinalDoor.LockedSound:Play()\n", "        task.delay(6, function() build.FinalDoor.LockedSound:Play() end)\n")
        self.assertFalse(end(DOOR, late, no="the second time")[0].done)
        self.assertIn("the locked sound plays the second time", " ".join(missing))

    def test_what_works_only_in_his_first_life_is_a_fault(self):
        proof = p.Proof("sparkles on my back", "Back", "", (("Shine", "particles on him"),), ("he shines",), ("no",), 'must("he shines", function() return me:sparks() end)')
        code = '''=== build
make("Part", root, {Name = "Post", Size = v3(1, 5, 1), Position = v3(0, 2.5, -30), Color = rgb(110, 70, 40)})
=== server Main
local Players = game:GetService("Players")
local function on(c)
    local e = Instance.new("ParticleEmitter")
    e.Name = "Shine"
    e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
    e.Parent = c:WaitForChild("HumanoidRootPart")
end
local function add(player)
    if player.Character then on(player.Character) end
    player.CharacterAdded:%s(on)
end
Players.PlayerAdded:Connect(add)
for _, player in Players:GetPlayers() do add(player) end
'''
        self.assertTrue(end(proof, code % "Connect")[0].done)
        now = end(proof, code % "Once")[0]
        self.assertFalse(now.done)
        self.assertIn("after he died", " ".join(now.faults))

    def test_a_script_that_is_true_in_the_empty_place_is_sent_back(self):
        self.assertTrue(p.sound(p.replace(DOOR, play='must("he is alive", function() return not me:dead() end)')))
        self.assertTrue(p.sound(p.replace(DOOR, play='me:fly()\nmust("x", function() return seen("Key") end)')))
        self.assertFalse(p.sound(DOOR))

    def test_a_script_that_needs_no_code_proves_nothing(self):
        play = 'must("the door is there", function() return solid("FinalDoor") end)'
        self.assertFalse(end(p.replace(DOOR, play=play), BUILD)[0].done)

    def test_a_failed_line_is_never_forgiven(self):
        play = 'local n = heard("LockedSound")\nme:touch("FinalDoor")\nmust("it is heard", function() return heard("LockedSound") == n + 1 end)\nstays("shut", function() return solid("FinalDoor") end, 1)\nwait(3)\n'
        now, missing, _, line, ask = end(p.replace(DOOR, play=play + 'must("still heard much later", function() return playing("LockedSound") end, .3)'), BUILD)
        self.assertFalse(now.done or missing)
        self.assertTrue(line)                                              # all of his is in the log, so the line itself is mended
        judge = next(q for q in ask.asked if "Go through every MUST" in q)
        self.assertIn("still heard much later", judge)                     # among the others: the judge does not learn that it failed
        self.assertNotRegex(judge, r"(?i)\bfailed\b")
        self.assertFalse(any("VERDICT" in q for q in ask.asked))
        now, *_, ask = end(p.replace(DOOR, play=play), BUILD)
        self.assertTrue(now.done)
        reader = next(q for q in ask.asked if "VERDICT" in q)
        self.assertNotIn(DOOR.must[0], reader)                             # the second reader does not learn what was promised

    def test_the_log_tells_what_happened(self):
        code = '''=== build
make("Part", root, {Name = "Chest", Size = v3(4, 4, 4), Position = v3(0, 2, -20), Color = rgb(90, 60, 40)})
make("Part", root, {Name = "Lamp", Size = v3(2, 2, 2), Position = v3(12, 1, -20), Color = rgb(90, 60, 40)})
local tool = make("Tool", root, {Name = "Torch"})
local gate = make("Part", root, {Name = "Gate", Size = v3(8, 8, 1), Position = v3(0, 4, -40), Color = rgb(90, 60, 40), Transparency = .9, CanCollide = false})
make("Sound", gate, {Name = "Music", SoundId = "rbxasset://sounds/bass.wav", Looped = true, Playing = true})
make("Part", tool, {Name = "Handle", Size = v3(1, 3, 1), Position = v3(-12, 1.5, -20), Color = rgb(90, 60, 40), Anchored = false})
=== server Main
local chest = workspace:WaitForChild("Log").Chest
task.wait(3)
local at = chest.CFrame
for i = 1, 14 do chest.CFrame = at * CFrame.new((-1) ^ i * .2, 0, 0) task.wait(.07) end
chest.CFrame = at
=== server Music
local gate = workspace:WaitForChild("Log").Gate
gate.Music:Play()
gate.Touched:Once(function(hit)
    hit.Parent.HumanoidRootPart.AssemblyLinearVelocity = Vector3.new(0, 90, 0)
    game:GetService("TweenService"):Create(gate.Music, TweenInfo.new(1), {Volume = 0}):Play()
    task.wait(1.2)
    gate.Music:Stop()
end)
=== client Main
task.wait(2)
workspace:WaitForChild("Log").Lamp.Material = Enum.Material.Neon
'''
        proof = p.Proof("x", "Log", "", (("Chest", "x"),), ("x",), (), 'wait(5)\nlocal p2 = join()\np2:touch("Torch")\nwait(1)\nmust("he has it", function() return p2:held() == "Torch" end)\np2:quit()\nme:walk("Lamp")\nme:go(v3(0, 3, -24))\nme:run(25)\nwait(2)')
        _, got, faults, _ = p.Trial().run(proof, built(code))
        told = p.story(got)
        self.assertTrue(got.ok, got)
        self.assertRegex(told, r"Chest shakes to and fro, \d+ times, by up to 0\.2")
        self.assertRegex(told, r"Lamp \(only on Player1's own screen\) glows")
        self.assertRegex(told, r"(?s)> Player2 walks into or onto Torch\n.*Player2 holds Torch")
        self.assertIn("> Player2 leaves the game", told)
        self.assertEqual(1, told.count("Player1 is thrown up into the air"))
        self.assertRegex(told, r"(?s)straight on.*Music in Gate: volume 0\.5 -> 0.*Music in Gate stops: silence")

    def test_a_wave_of_his_own_arm_and_a_glance_are_seen(self):
        code = '''=== build
npc("Keeper", root, v3(0, 0, -20), {})
=== server Main
local Players = game:GetService("Players")
local keeper = workspace:WaitForChild("Look").Keeper
task.wait(3)
local player = Players:GetPlayers()[1]
local arm = player.Character.RightUpperArm.RightShoulder
local rest = arm.C0
for i = 1, 20 do arm.C0 = rest * CFrame.Angles(0, 0, math.rad(130 + (i % 4) * 15)) task.wait(.1) end
arm.C0 = rest
local at = keeper:GetPivot().Position
local to = player.Character:GetPivot().Position
keeper:PivotTo(CFrame.lookAt(at, Vector3.new(to.X, at.Y, to.Z)))
'''
        proof = p.Proof("x", "Look", "", (("Keeper", "x"),), ("x",), (), 'me:near("Keeper", 5)\nwait(6)\nmust("he is there", function() return seen("Keeper") end)')
        _, got, _, _ = p.Trial().run(proof, built(code))
        told = p.story(got)
        self.assertRegex(told, r"RightHand on Player1's body wobbles")
        alone = code.split("=== server Main")[0] + '''=== client Main
task.wait(3)
local arm = game:GetService("Players").LocalPlayer.Character.RightUpperArm.RightShoulder
local rest = arm.C0
for i = 1, 20 do arm.C0 = rest * CFrame.Angles(0, 0, math.rad(130 + (i % 4) * 15)) task.wait(.1) end
'''
        self.assertRegex(p.story(p.Trial().run(proof, built(alone))[1]), r"RightHand on Player1's body \(only on Player1's own screen\) wobbles")
        self.assertRegex(told, r"Keeper turns, and now faces Player1")

    def test_the_answers_are_read(self):
        proof, wrong = p.understood("it opens only for two coins", 'NAME Coin Door\nSAY x\nTHINGS\n1. Door | a door\nMUST\n1. a\nNOT\n1. b\n=== play\n```lua\nme:touch("Gate")\nmust("a", function() return seen("Door") end)\n```\nThis script checks the door for him.')
        self.assertEqual((("Door", "a door"),), proof.things)
        self.assertTrue(proof.play.endswith("end)"))
        self.assertEqual(2, len(wrong), wrong)                             # Gate is not in THINGS, and "only" has no stays
        hit = p.tidy({("server", "Hit", "Sword"): "local tool = script.Parent\ntool.Activated:Connect(function() print(Players:GetPlayers(), game.Teams) end)"})
        self.assertEqual(1, hit["server", "Hit", "Sword"].count("GetService"))  # the service that it forgot
        self.assertEqual({}, p.tidy({("server", "Main", ""): "(no changes)"}))
        agreed, why = p.read_by_another(lambda q: 'PIECE "a door" | not shown\nVERDICT YES', DOOR, p.Played())
        self.assertFalse(agreed)                                           # a yes with a hole in it is none


if __name__ == "__main__":
    unittest.main()
