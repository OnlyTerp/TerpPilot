-- hazard | something that hurts or kills whoever touches it: lava, acid, spikes, a laser, a saw or a turning bar
-- has | look in out react
-- style | lava acid spikes laser saw bar fire | lava | what it looks like
-- damage | 0..100 | 100 | health it takes each second, 100 = it kills at once
-- width | 3..160 | 12 | studs to the side
-- long | 1..160 | 12 | studs away from the player
-- moves | still spins slides spreads rises | still | spreads = it slowly gets wider, rises = it slowly gets higher
-- speed | 0.1..20 | 3 | how fast it moves: for spins 3 is one turn in two seconds, for the others studs a second
-- off | 0..60 | 0 | seconds it is harmless in turns, 0 = always dangerous
-- on | 0.5..60 | 3 | seconds it is dangerous, when `off` is used
-- warns | 0..10 | 1 | seconds it flashes before it gets dangerous again, when `off` is used
-- begins | once signal | once | signal = harmless and still until a linked block sets it off
=== build
local flat = STYLE == "lava" or STYLE == "acid"
local heart
if flat then heart = part(NAME .. "Core", v3(WIDTH, .6, LONG), v3(0, .3, 0), COLOR, if STYLE == "lava" then "CrackedLava" else "Neon", {CanCollide = false})
elseif STYLE == "laser" then
    heart = part(NAME .. "Core", v3(WIDTH, .5, .5), v3(0, 2.2, 0), COLOR, "Neon", {CanCollide = false})
    for _, x in {-1, 1} do part("Post", v3(1.2, 5, 1.2), v3(x * (WIDTH / 2 + .6), 2.5, 0), INK, "Metal") end
elseif STYLE == "bar" or STYLE == "saw" then
    heart = part(NAME .. "Core", if STYLE == "bar" then v3(WIDTH, 1.4, 1.4) else v3(WIDTH, WIDTH, .6), v3(0, if STYLE == "bar" then 1.8 else WIDTH / 2, 0), COLOR, if STYLE == "bar" then "Neon" else "Metal", {CanCollide = false})
    if STYLE == "bar" then part("Hub", v3(2, 3, 2), v3(0, 1.5, 0), INK, "Metal", {CanCollide = false}) end
elseif STYLE == "fire" then
    heart = part(NAME .. "Core", v3(WIDTH, 1, LONG), v3(0, .5, 0), COLOR, "CrackedLava", {CanCollide = false})
    puffs(heart, "Flames", "fire", 30)
else
    heart = part(NAME .. "Core", v3(WIDTH, 1.6, LONG), v3(0, .8, 0), COLOR, "Metal", {CanCollide = false})
    local wide, deep = math.clamp(math.floor(WIDTH / 3), 1, 8), math.clamp(math.floor(LONG / 3), 1, 6)
    for x = 1, wide do for z = 1, deep do
        make("WedgePart", block, {Name = "Spike", Size = v3(1, 2.4, 1), Position = v3((x - (wide + 1) / 2) * WIDTH / wide, 2.4, (z - (deep + 1) / 2) * LONG / deep), Color = COLOR, Material = "Metal", CanCollide = false})
    end end
end
finish(heart)
=== server
--use player
--if message
--use tell
--end
--use happened
local danger = BEGINS == "once"
local usual, last = heart.Color, {}
local function hurt(hit)
    local player = playerOf(hit)
    if not player or not danger or time() < (last[player] or 0) then return end
    last[player] = time() + 1
    player.Character:FindFirstChildOfClass("Humanoid"):TakeDamage(DAMAGE)
    happened(player)
end
heart.Touched:Connect(hurt)
Players.PlayerRemoving:Connect(function(player) last[player] = nil end)
task.spawn(function()                               -- who stays in it is hurt again and again
    while task.wait(.25) do
        for _, p in workspace:GetPartsInPart(heart) do
            if p.Name == "HumanoidRootPart" or p.Name == "LeftFoot" or p.Name == "Left Leg" then hurt(p) end
        end
    end
end)
local function run()
    danger = true
    --if moves=spins
    task.spawn(function()
        while true do heart.CFrame *= CFrame.Angles(@AXIS@, task.wait() * SPEED) end
    end)
    --end
    --if moves=slides
    task.spawn(function()
        local place, long = heart.CFrame, math.max(6, WIDTH * .8)
        while true do
            heart.CFrame = place * CFrame.new(math.sin(time() * SPEED / long * 2) * long, 0, 0)
            task.wait()
        end
    end)
    --end
    --if moves=spreads|rises
    task.spawn(function()
        local place, shape, much = heart.CFrame, heart.Size, 0
        while much < 40 do
            much += task.wait() * SPEED
            --if moves=spreads
            heart.Size = shape + Vector3.new(much, 0, much)
            --else
            heart.Size = shape + Vector3.new(0, much, 0)
            --end
            heart.CFrame = place + Vector3.new(0, (heart.Size.Y - shape.Y) / 2, 0)
        end
    end)
    --end
    --if off
    while true do
        task.wait(ON)
        danger = false
        heart.Color = Color3.new(.35, .35, .38)
        task.wait(math.max(0, OFF - WARNS))
        for n = 1, math.floor(WARNS / .25) do       -- look out, here it comes
            heart.Color = if n % 2 == 1 then Color3.new(1, .95, .4) else Color3.new(.35, .35, .38)
            task.wait(.25)
        end
        heart.Color = usual
        danger = true
    end
    --end
end
--if begins=once
block.Go.Event:Connect(function(player) happened(player) end)
run()
--else
local running = false
block.Go.Event:Connect(function()
    if running then return end
    running = true
    run()
end)
--end
