-- spawner | drops or throws things into the game again and again: falling rocks, meteors, balls, crates, fruit
-- has | look in out react reward
-- what | rock ball crate fruit meteor | rock | what comes
-- every | 0.3..600 | 3 | seconds between two
-- most | 1..40 | 8 | never more than this many at the same time
-- lasts | 1..120 | 8 | seconds until one goes away again
-- width | 0..60 | 16 | studs over which they are scattered
-- hurts | 0..100 | 0 | health it takes when one hits a player
-- begins | once signal | once | signal = one for each time a linked block sets it off
=== build
local heart = ghost("Source", v3(math.max(1, WIDTH), 1, math.max(1, WIDTH)), v3(0, 28, 0))
local thing = make("Part", store, {Name = NAME .. "Thing", Size = v3(2.6, 2.6, 2.6), Color = COLOR, Anchored = false, Material = if WHAT == "crate" then "WoodPlanks" elseif WHAT == "rock" then "Rock" elseif WHAT == "meteor" then "CrackedLava" else "SmoothPlastic"})
if WHAT == "ball" or WHAT == "fruit" or WHAT == "meteor" then thing.Shape = Enum.PartType.Ball end
if WHAT == "meteor" then puffs(thing, "Trail", "fire", 20) end
if WHAT == "ball" then thing.CustomPhysicalProperties = PhysicalProperties.new(.7, .3, .8) end
if GLOW then make("PointLight", thing, {Name = "Glow", Color = COLOR, Range = 12, Brightness = 2}) end
if AURA ~= "none" then puffs(thing, "Aura", AURA, 8) end
GLOW, AURA = false, "none"
finish(heart)
=== server
--use player
--if message
--use tell
--end
--use happened
local model = game:GetService("ServerStorage"):WaitForChild("@BUILD@")[NAME .. "Thing"]
local dice = Random.new()
local count = 0
local function drop()
    if count >= MOST then return end
    count += 1
    local thing = model:Clone()
    local half = WIDTH / 2
    thing.Position = heart.Position + Vector3.new(dice:NextNumber(-half, half), 0, dice:NextNumber(-half, half))
    thing.Parent = block
    --if hurts|gives
    local done = false
    thing.Touched:Connect(function(hit)
        local player = playerOf(hit)
        if not player or done then return end
        done = true
        --if hurts
        player.Character:FindFirstChildOfClass("Humanoid"):TakeDamage(HURTS)
        --end
        happened(player)
        --if gives
        thing:Destroy()
        --end
    end)
    --end
    task.delay(LASTS, function()
        thing:Destroy()
        count -= 1
    end)
end
block.Go.Event:Connect(drop)
--if begins=once
while true do
    drop()
    task.wait(EVERY)
end
--end
