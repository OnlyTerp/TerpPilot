-- mover | a platform, elevator, raft or cart that goes to and fro and carries players
-- has | look in out react
-- also | Began | it leaves a stop
-- style | platform elevator raft cart | platform | what it looks like
-- way | up side away | side | where it goes: up and down, left and right, or away from the start
-- studs | 4..60 | 14 | how far it is to the last stop
-- seconds | 0.5..60 | 3 | from one stop to the next
-- wait | 0..60 | 1 | seconds it rests at each stop
-- stops | 2..6 | 2 | floors or stations, the ends counted
-- begins | once signal | once | once = it always goes, signal = each time a linked block sets it off it goes one stop further
-- width | 4..20 | 8 | studs
=== build
local materials = {platform = "Metal", elevator = "DiamondPlate", raft = "WoodPlanks", cart = "Wood"}
local heart = part("Floor", v3(WIDTH, 1, WIDTH), v3(0, .5, 0), COLOR, materials[STYLE])
for _, x in {-1, 1} do part("Trim", v3(.4, .3, WIDTH), v3(x * (WIDTH / 2 - .2), 1.1, 0), CREAM, "Neon", {CanCollide = false}) end
if STYLE == "elevator" then
    for _, x in {-1, 1} do for _, z in {-1, 1} do part("Bar", v3(.4, 8, .4), v3(x * (WIDTH / 2 - .3), 5, z * (WIDTH / 2 - .3)), INK, "Metal", {CanCollide = false}) end end
elseif STYLE == "cart" then
    for _, x in {-1, 1} do part("Side", v3(.5, 1.6, WIDTH), v3(x * (WIDTH / 2 - .25), 1.8, 0), WOOD, "Wood") end
end
finish(heart)
=== server
--if message
--use tell
--end
--use happened
local first = block:GetPivot()
local ways = {up = Vector3.new(0, 1, 0), side = Vector3.new(1, 0, 0), away = Vector3.new(0, 0, -1)}
local far = first:VectorToWorldSpace(ways[WAY]) * STUDS
local stop, step = 1, 1
local moving = false
local function go(player)
    if moving then return end
    moving = true
    if stop + step > STOPS or stop + step < 1 then step = -step end
    local from, to = far * ((stop - 1) / (STOPS - 1)), far * ((stop + step - 1) / (STOPS - 1))
    block.Began:Fire(player)
    -- An anchored part carries nobody by itself. With this speed on it Roblox takes along whoever stands on it
    heart.AssemblyLinearVelocity = (to - from) / SECONDS
    local since = time()
    repeat
        task.wait()
        block:PivotTo(first + from:Lerp(to, math.min(1, (time() - since) / SECONDS)))
    until time() - since >= SECONDS
    heart.AssemblyLinearVelocity = Vector3.zero
    stop += step
    happened(player)
    moving = false
end
block.Go.Event:Connect(go)
--if begins=once
while true do
    task.wait(WAIT)
    go()
end
--end
