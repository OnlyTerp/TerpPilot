-- pickup | things to collect by walking into them: coins, gems, keys, apples, potions, power-ups
-- has | look in out react reward
-- style | coin gem key star orb fruit potion box heart | coin | what they look like
-- count | 1..30 | 5 | how many
-- spread | row circle scatter | row | how they lie
-- back | 0..3600 | 5 | seconds until one is there again, 0 = never
-- begins | once signal | once | signal = they only appear when a linked block sets it off, each time anew
-- bounces | yes no | no | each time one appears it falls in from above and bounces a few times
-- magnet | 0..30 | 0 | they fly to a player who is this many studs near
=== build
local rows = math.ceil(COUNT / 6)
local heart = ghost("Middle", v3(1, 1, 1), v3(0, 2.6, 0))
for i = 1, COUNT do
    local at = v3(0, 2.6, 0)
    if SPREAD == "circle" and COUNT > 1 then
        local turn = i / COUNT * math.pi * 2
        at = v3(math.sin(turn) * (3 + COUNT * .6), 2.6, math.cos(turn) * (3 + COUNT * .6))
    elseif COUNT > 1 then
        local column, row = (i - 1) % 6, (i - 1) // 6
        local wide = math.min(COUNT - row * 6, 6)
        at = v3((column - (wide - 1) / 2) * 5, 2.6, (row - (rows - 1) / 2) * 5)
        if SPREAD == "scatter" then at += v3((i * 7 % 5 - 2) * .6, 0, (i * 11 % 7 - 3) * .9) end
    end
    local thing
    if STYLE == "coin" then thing = make("Part", block, {Shape = "Cylinder", Size = v3(.5, 2.6, 2.6), CFrame = cf(at.X, at.Y, at.Z) * CFrame.Angles(0, math.rad(90), 0), Material = "Metal"})
    elseif STYLE == "gem" then thing = make("Part", block, {Size = v3(1.7, 1.7, 1.7), CFrame = cf(at.X, at.Y, at.Z) * CFrame.Angles(math.rad(45), 0, math.rad(35)), Material = "Glass"})
    elseif STYLE == "key" then thing = make("Part", block, {Size = v3(2.4, .5, .4), Position = at, Material = "Metal"})
        weld(thing, make("Part", block, {Name = "Bow", Shape = "Cylinder", Size = v3(.4, 1.4, 1.4), CFrame = cf(at.X - 1.5, at.Y, at.Z) * CFrame.Angles(0, math.rad(90), 0), Color = COLOR, Material = "Metal", Anchored = false, CanCollide = false}))
        weld(thing, make("Part", block, {Name = "Bit", Size = v3(.4, .8, .4), Position = at + v3(.9, -.5, 0), Color = COLOR, Material = "Metal", Anchored = false, CanCollide = false}))
    elseif STYLE == "box" then thing = make("Part", block, {Size = v3(2, 2, 2), Position = at, Material = "WoodPlanks"})
    elseif STYLE == "potion" then thing = make("Part", block, {Shape = "Cylinder", Size = v3(2, 1.5, 1.5), CFrame = cf(at.X, at.Y, at.Z) * CFrame.Angles(0, 0, math.rad(90)), Material = "Glass"})
    elseif STYLE == "star" then thing = make("Part", block, {Size = v3(1.5, 1.5, .5), CFrame = cf(at.X, at.Y, at.Z) * CFrame.Angles(0, 0, math.rad(45)), Material = "Neon"})
    else thing = make("Part", block, {Shape = "Ball", Size = v3(1.9, 1.9, 1.9), Position = at, Material = if STYLE == "orb" then "Neon" else "SmoothPlastic"}) end
    thing.Name, thing.Color, thing.CanCollide = NAME .. i, COLOR, false
    if MOTION ~= "none" then thing:SetAttribute("Motion", MOTION) end
    if GLOW then make("PointLight", thing, {Name = "Glow", Color = COLOR, Range = 10, Brightness = 1.5}) end
    noise(thing)
    if BURST ~= "none" then puffs(thing, "Burst", BURST, 0) end
    if AURA ~= "none" then puffs(thing, "Aura", AURA, 5) end
end
GLOW, SOUND, BURST, MOTION, AURA = false, "none", "none", "none", "none"      -- each of them has it already
finish(heart)
=== server
--use player
--if message|shake
--use tell
--end
--if magnet
--use rootof
--end
local function taken(player, thing)
    --if gives
    player:SetAttribute(GIVES, (player:GetAttribute(GIVES) or 0) + WORTH)
    --end
    --if sound
    thing.Sound:Play()
    --if sound=chime
    task.delay(.09, function() thing.High:Play() end)
    task.delay(.18, function() thing.Highest:Play() end)
    --end
    --end
    --if burst
    thing.Burst:Emit(20)
    --end
    --if shake
    shared.Screen:FireClient(player, "shake", .4)
    --end
    --if message
    tell(player, MESSAGE)
    --end
    block:SetAttribute("Times", (block:GetAttribute("Times") or 0) + 1)
    block.Did:Fire(player)
end
local function look(thing, on)                      -- hidden, not destroyed: the sound is still heard and it can come back
    for _, p in {thing, thing:FindFirstChild("Glow"), thing:FindFirstChild("Aura")} do
        if p:IsA("BasePart") then p.Transparency = if on then 0 else 1 else p.Enabled = on end
    end
    for _, p in thing:GetConnectedParts() do p.Transparency = if on then 0 else 1 end
    thing.CanTouch = on
end
--if bounces
local TweenService = game:GetService("TweenService")
local function drop(thing, place)                   -- while it falls it does not spin
    thing:SetAttribute("Motion", nil)
    thing.CFrame = place + Vector3.new(0, 5, 0)
    TweenService:Create(thing, TweenInfo.new(1.2, Enum.EasingStyle.Bounce), {CFrame = place}):Play()
    task.wait(1.2)
    --if motion
    thing:SetAttribute("Motion", MOTION)
    --end
end
--end
local things = {}
for i = 1, COUNT do
    local thing = block[NAME .. i]
    local place, free = thing.CFrame, true
    local function appear()
        thing.CFrame = place
        look(thing, true)
        free = true
        --if bounces
        task.spawn(drop, thing, place)
        --end
    end
    table.insert(things, {part = thing, appear = appear, free = function() return free end})
    --if begins=signal
    free = false
    look(thing, false)
    --end
    thing.Touched:Connect(function(hit)
        local player = playerOf(hit)
        if not player or not free or (hit.Position - thing.Position).Magnitude > 12 then return end
        free = false
        look(thing, false)
        taken(player, thing)
        --if begins=once and back
        task.wait(BACK)
        --if magnet and motion
        thing:SetAttribute("Motion", MOTION)
        --end
        appear()
        --end
    end)
end
block.Go.Event:Connect(function()
    for _, thing in things do if not thing.free() then thing.appear() end end
end)
--if magnet
while true do                                       -- pull what is near towards him
    local dt = task.wait()
    for _, thing in things do
        local best, far
        for _, player in Players:GetPlayers() do
            local root = rootOf(player)
            local way = root and root.Position - thing.part.Position
            if way and way.Magnitude <= MAGNET and (not far or way.Magnitude < far) then best, far = way, way.Magnitude end
        end
        if best and thing.free() and far > .5 then
            thing.part:SetAttribute("Motion", nil)  -- it flies now
            thing.part.CFrame += best.Unit * math.min(far, 22 * dt)
        end
    end
end
--end
