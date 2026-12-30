-- platforms | one platform or a row of them to jump on: plain ones, ones that fall when stepped on, ones that vanish and come back, slippery ones; also a bridge that breaks
-- has | look in out react
-- kind | plain falls blinks slippery | plain | falls = drops after somebody steps on it, blinks = is there and gone in turns
-- count | 1..10 | 5 | how many jumps
-- space | 0..9 | 4 | studs of air between two, 0 = a bridge
-- climb | 0..4 | 0 | each one is this much higher than the last
-- width | 3..16 | 7 | studs
-- delay | 0..10 | 0.6 | falls: seconds between the step and the fall
-- back | 1..60 | 4 | falls: seconds until it is back. blinks: seconds it is there, and seconds it is gone
-- turns | yes no | no | each one turns around itself all the time
-- made | metal wood stone glass grass ice | metal | what it is made of
-- warns | yes no | yes | it shakes or flashes before it goes
=== build
local heart
local materials = {metal = "Metal", wood = "WoodPlanks", stone = "Slate", glass = "Glass", grass = "Grass", ice = "Ice"}
for i = 1, COUNT do
    local at = SPOTS[i]
    local p = part(NAME .. i, v3(WIDTH, 1, WIDTH), v3(at[1], at[2], at[3]), COLOR, if KIND == "slippery" then "Ice" elseif KIND == "blinks" then "Neon" else materials[MADE])
    if KIND == "slippery" then p.CustomPhysicalProperties = PhysicalProperties.new(.9, 0, 0, 100, 1) end
    if KIND == "plain" then part("Edge", v3(WIDTH + .4, .4, WIDTH + .4), v3(at[1], at[2] - .4, at[3]), INK, "Slate", {CanCollide = false}) end
    if TURNS then p:SetAttribute("Motion", "spin") end
    heart = heart or p
end
finish(heart)
=== server
--if kind=falls|plain|slippery
--use player
--end
--if message
--use tell
--end
--use happened
--if kind=falls
local TweenService = game:GetService("TweenService")
--end
local function solid(p, yes)
    p.CanCollide = yes
    p.Transparency = if yes then 0 else 1
end
--if kind=falls
local busy = {}
local function fall(p, player)
    if busy[p] then return end
    busy[p] = true
    local place = p.CFrame
    --if warns
    local stop = time() + DELAY
    while time() < stop do                          -- it shakes first
        p.CFrame = place * CFrame.Angles(math.random() * .06 - .03, 0, math.random() * .06 - .03)
        task.wait(.04)
    end
    p.CFrame = place
    --else
    task.wait(DELAY)
    --end
    happened(player)
    p.CanCollide = false
    TweenService:Create(p, TweenInfo.new(.9, Enum.EasingStyle.Quad, Enum.EasingDirection.In), {CFrame = place - Vector3.new(0, 26, 0), Transparency = 1}):Play()
    task.wait(1 + BACK)
    p.CFrame = place
    solid(p, true)
    busy[p] = nil
end
for i = 1, COUNT do
    local p = block[NAME .. i]
    p.Touched:Connect(function(hit)
        local player = playerOf(hit)
        if player then fall(p, player) end
    end)
end
block.Go.Event:Connect(function(player)
    for i = 1, COUNT do task.spawn(fall, block[NAME .. i], player) end
end)
--else
local function gone(player)                         -- all of them, for a while
    for i = 1, COUNT do solid(block[NAME .. i], false) end
    happened(player)
    task.wait(BACK)
    for i = 1, COUNT do solid(block[NAME .. i], true) end
end
block.Go.Event:Connect(gone)
--if kind=plain|slippery
local last = {}                                     -- the piece each player stood on before
for i = 1, COUNT do
    block[NAME .. i].Touched:Connect(function(hit)
        local player = playerOf(hit)
        if not player or last[player] == i then return end
        last[player] = i
        happened(player)
        task.wait(2)
        if last[player] == i then last[player] = nil end
    end)
end
Players.PlayerRemoving:Connect(function(player) last[player] = nil end)
--end
--if kind=blinks
local function blink(i)
    local p = block[NAME .. i]
    if i % 2 == 0 then task.wait((BACK + GONE) / 2) end     -- in turns with its neighbour
    while true do
        --if warns
        task.wait(math.max(0, BACK - .9))
        for n = 1, 3 do
            p.Transparency = .6
            task.wait(.15)
            p.Transparency = 0
            task.wait(.15)
        end
        --else
        task.wait(BACK)
        --end
        solid(p, false)
        task.wait(GONE)
        solid(p, true)
    end
end
for i = 1, COUNT do task.spawn(blink, i) end
--end
--end
