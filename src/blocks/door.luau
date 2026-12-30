-- door | a door, gate, trapdoor, wall of fog or secret wall that lets players through and shuts again
-- has | look in out gate react
-- style | door gate bars fog trapdoor wall | door | what it looks like
-- moves | slide swing lift fade | slide | how it gets out of the way
-- opens | near touch use signal | near | near = when a player walks up, use = he presses a key at it, signal = only when a linked block sets it off
-- reach | 3..40 | 9 | studs at which near counts
-- seconds | 0..600 | 4 | stays open this long after the player is gone, 0 = for good
-- slow | 0.1..12 | 0.6 | seconds that opening or shutting takes
-- starts | shut open | shut | open = it stands open and shuts when it is set off
-- width | 4..24 | 8 | studs
=== build
local tall = if STYLE == "trapdoor" then 1 else 10
local leaf
if STYLE == "trapdoor" then
    leaf = part(NAME .. "Leaf", v3(WIDTH, 1, WIDTH), v3(0, 6, 0), COLOR, "WoodPlanks")
    for _, x in {-1, 1} do
        part("Edge", v3(2, 1, WIDTH + 4), v3(x * (WIDTH / 2 + 1), 6, 0), STONE, "Slate")
        part("Edge", v3(WIDTH, 1, 2), v3(0, 6, x * (WIDTH / 2 + 1)), STONE, "Slate")
        for _, z in {-1, 1} do part("Leg", v3(1.4, 5.5, 1.4), v3(x * (WIDTH / 2 + 1), 2.75, z * (WIDTH / 2 + 1)), INK, "Slate") end
    end
    for i = 1, 6 do part("Step", v3(3, 1, 2), v3(WIDTH / 2 + 3.5, i - .5, 13 - i * 2), STONE, "Slate") end
else
    local materials = {door = "WoodPlanks", gate = "Wood", bars = "Metal", fog = "Glass", wall = "Brick"}
    leaf = part(NAME .. "Leaf", v3(WIDTH, tall, if STYLE == "wall" then 2 else 1), v3(0, tall / 2, 0), COLOR, materials[STYLE])
    if STYLE == "fog" then leaf.Transparency = .35 puffs(leaf, "Mist", "steam", 14) end
    if STYLE ~= "wall" then
        for _, x in {-1, 1} do part("Post", v3(1.4, tall + 1, 2), v3(x * (WIDTH / 2 + .7), tall / 2 + .5, 0), INK, "Slate") end
        part("Beam", v3(WIDTH + 2.8, 1.4, 2), v3(0, tall + 1.7, 0), INK, "Slate")
    else
        for _, x in {-1, 1} do part("Side", v3(6, tall + 1, 2), v3(x * (WIDTH / 2 + 3), tall / 2 + .5, 0), COLOR, "Brick") end
    end
end
if OPENS == "use" then prompt(leaf, "Open", "") end
finish(leaf)
=== server
--use player
--use rootof
--use gap
--if needs
--use tell
--use pay
--end
--use happened
local TweenService = game:GetService("TweenService")
local shut = heart.CFrame
local AWAY = {
    slide = CFrame.new(heart.Size.X * .98, 0, 0),
    lift = CFrame.new(0, heart.Size.Y * .98, 0),
    --if style=trapdoor
    swing = CFrame.new(-heart.Size.X / 2, 0, 0) * CFrame.Angles(0, 0, math.rad(-88)) * CFrame.new(heart.Size.X / 2, 0, 0),
    --else
    swing = CFrame.new(-heart.Size.X / 2, 0, 0) * CFrame.Angles(0, math.rad(88), 0) * CFrame.new(heart.Size.X / 2, 0, 0),
    --end
    fade = CFrame.new(),
}
local see = heart.Transparency
local change = 0
local function move(open, seconds)
    change += 1
    local mine = change
    local goal = {CFrame = if open then shut * AWAY[MOVES] else shut}
    if MOVES == "fade" then goal.Transparency = if open then 1 else see end
    TweenService:Create(heart, TweenInfo.new(seconds, Enum.EasingStyle.Sine), goal):Play()
    task.wait(seconds)
    if mine == change then heart.CanCollide = not open end
    block:SetAttribute("Open", open)
end
--if starts=open
move(true, 0)
--end
local busy = false
local function setOff(player)
    if busy then return end
    --if needs
    if player and not pay(player) then return end
    --end
    busy = true
    happened(player)
    move(STARTS == "shut", SLOW)
    if SECONDS == 0 then return end                 -- it stays like that
    --if opens=near
    while true do                                   -- it waits for the last one to walk through
        local someone = false
        for _, other in Players:GetPlayers() do if gap(other, heart) <= REACH then someone = true end end
        if not someone then break end
        task.wait(.2)
    end
    --end
    task.wait(SECONDS)
    move(STARTS ~= "shut", SLOW)
    busy = false
end
block.Go.Event:Connect(setOff)
--if opens=touch
heart.Touched:Connect(function(hit)
    local player = playerOf(hit)
    if player and gap(player, heart) < 6 then setOff(player) end
end)
--end
--if opens=use
heart.Prompt.Triggered:Connect(setOff)
--end
--if opens=near
while task.wait(.2) do
    for _, player in Players:GetPlayers() do
        if not busy and gap(player, heart) <= REACH then task.spawn(setOff, player) end
    end
end
--end
