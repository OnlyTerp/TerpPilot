-- tool | something the player holds: a sword, axe, hammer, wand, torch, potion, food, fishing rod
-- has | in out react
-- style | sword axe hammer wand torch potion food rod | sword | what it looks like
-- damage | 0..500 | 25 | health a hit takes from enemies, 0 = it hurts nobody
-- wait | 0.1..120 | 0.7 | seconds between two uses, so that nobody can spam it
-- trail | yes no | no | a shining trail behind each swing
-- uses | 0..99 | 0 | it is used up after this many times, 0 = never. For potions and food
-- from | start signal | start | start = everybody has it from the beginning, signal = a player gets it when a linked block sets it off
-- color | color | silver | its main colour
=== build
local tool = make("Tool", if FROM == "start" then game.StarterPack else store, {Name = NAME, RequiresHandle = true, CanBeDropped = false})
local function piece(name, size, at, color, material)
    return make("Part", tool, {Name = name, Size = size, Position = at, Color = color, Material = material, Anchored = false, CanCollide = false, Massless = true})
end
local handle
if STYLE == "sword" or STYLE == "axe" or STYLE == "hammer" or STYLE == "wand" or STYLE == "torch" or STYLE == "rod" then
    local long = if STYLE == "sword" then 1.4 elseif STYLE == "rod" then 5 else 3
    handle = piece("Handle", v3(.35, long, .35), v3(0, 0, 0), WOOD, "Wood")
    local head = if STYLE == "sword" then {v3(.5, 3.6, .15), 2.5, "Metal"} elseif STYLE == "axe" then {v3(1.6, 1.2, .3), 1.3, "Metal"} elseif STYLE == "hammer" then {v3(1.8, 1.1, 1.1), 1.6, "Metal"} elseif STYLE == "rod" then {v3(.12, 2, .12), 3, "Metal"} else {v3(.7, .7, .7), 1.7, "Neon"}
    weld(handle, piece("Head", head[1], v3(0, head[2], 0), COLOR, head[3]))
    if STYLE == "sword" then weld(handle, piece("Guard", v3(1.5, .25, .4), v3(0, .75, 0), INK, "Metal")) tool.Grip = cf(0, -.4, 0) else tool.Grip = cf(0, -.9, 0) end
    if STYLE == "torch" then make("PointLight", tool.Head, {Name = "Glow", Color = COLOR, Range = 26, Brightness = 2}) puffs(tool.Head, "Flame", "fire", 14) end
else
    handle = piece("Handle", v3(.9, 1.2, .9), v3(0, 0, 0), COLOR, if STYLE == "potion" then "Glass" else "SmoothPlastic")
    weld(handle, piece("Top", v3(.4, .5, .4), v3(0, .8, 0), WOOD, "Wood"))
end
if TRAIL then
    local head = tool:FindFirstChild("Head") or handle
    local low, high = make("Attachment", head, {Name = "Low", Position = v3(0, -head.Size.Y / 2, 0)}), make("Attachment", head, {Name = "High", Position = v3(0, head.Size.Y / 2, 0)})
    make("Trail", handle, {Name = "Trail", Attachment0 = low, Attachment1 = high, Color = ColorSequence.new(COLOR, CREAM), Transparency = NumberSequence.new(.2, 1), Lifetime = .25, LightEmission = 1, Enabled = false})
end
if BURST ~= "none" then puffs(handle, "Burst", BURST, 0) end
noise(handle)
=== server in tool
--use player
--if message
--use tell
--end
local tool = script.Parent
local handle = tool:WaitForChild("Handle")
local grip = tool.Grip
local ready, used = 0, 0
local function hit(player)
    -- Everything in front of him, each enemy once
    local root = player.Character:FindFirstChild("HumanoidRootPart")
    local struck = {}
    for _, p in workspace:GetPartBoundsInBox(root.CFrame * CFrame.new(0, 0, -4), Vector3.new(7, 7, 8)) do
        local body = p:FindFirstAncestorWhichIsA("Model")
        local human = body and body:FindFirstChildOfClass("Humanoid")
        if human and not struck[human] and not Players:GetPlayerFromCharacter(body) then
            struck[human] = true
            human:TakeDamage(DAMAGE)
        end
    end
end
tool.Activated:Connect(function()
    local player = Players:GetPlayerFromCharacter(tool.Parent)
    if not player or not rootOf(player) or time() < ready then return end
    ready = time() + WAIT                           -- the server keeps the pause, so clicking faster does not help
    --if sound
    handle.Sound:Play()
    --end
    --if burst
    handle.Burst:Emit(16)
    --end
    --if message
    tell(player, MESSAGE)
    --end
    --if damage
    hit(player)
    --end
    block:SetAttribute("Times", (block:GetAttribute("Times") or 0) + 1)
    block.Did:Fire(player)
    --if trail
    handle.Trail.Enabled = true
    --end
    for _, turn in {-35, -80, -40, 0} do            -- the swing
        tool.Grip = grip * CFrame.Angles(math.rad(turn), 0, 0)
        task.wait(.06)
    end
    --if trail
    handle.Trail.Enabled = false
    --end
    --if uses
    used += 1
    if used >= USES then tool:Destroy() end
    --end
end)
=== server
--if from=signal
local model = game:GetService("ServerStorage"):WaitForChild("@BUILD@")[NAME]
block.Go.Event:Connect(function(player)
    if not player or player.Backpack:FindFirstChild(NAME) or player.Character and player.Character:FindFirstChild(NAME) then return end
    model:Clone().Parent = player.Backpack
end)
--end
