-- machine | the heart of a tycoon: a dropper lets things fall on a belt, their worth waits in a collector until the player steps on it. Upgrades make it worth more
-- has | look out react
-- gives | item | Coins | the number it earns
-- worth | 1..10000 | 1 | for each drop
-- every | 0.5..60 | 2 | seconds between two drops
-- better | worth speed | worth | what an upgrade does: each drop is worth more, or it works faster
-- upgrades | 0..10 | 3 | how many upgrades can be bought at its button
-- price | 1..100000 | 5 | of the first upgrade, the next one costs twice, then three times as much
-- auto | yes no | no | yes = the money comes by itself, without stepping on the collector
-- what | text | Block | what falls out of it
=== build
part("Tower", v3(6, 10, 6), v3(-9, 5, -6), INK, "Metal")
part("Hopper", v3(7, 1.4, 7), v3(-9, 10.6, -6), COLOR, "Metal")
local nose = part("Nose", v3(3, 1.6, 3), v3(-4.6, 8.4, -6), COLOR, "DiamondPlate")
part("Belt", v3(16, 1, 4), v3(3.4, 1, -6), rgb(52, 58, 74), "DiamondPlate")
for _, z in {-1, 1} do part("Rail", v3(16, .5, .4), v3(3.4, 1.7, -6 + z * 2.1), COLOR, "Metal") end
part("Crusher", v3(5, 6, 6), v3(13.4, 3, -6), INK, "Metal")
part("Glowing", v3(.3, 3, 3), v3(10.8, 3, -6), COLOR, "Neon", {CanCollide = false})
local drop = part("Drop", v3(1.6, 1.6, 1.6), v3(-4.6, 7, -6), rgb(255, 206, 84), "Neon", {CanCollide = false})
local heart = part(NAME .. "Collector", v3(7, .6, 7), v3(8, .3, 5), COLOR, "Neon")
caption(heart, if AUTO then WHAT .. " machine" else "Collect", 4, "Word")
if UPGRADES > 0 then
    local button = part(NAME .. "Upgrade", v3(5, 1, 5), v3(-4, .5, 5), rgb(255, 206, 84), "Metal")
    prompt(button, "Upgrade", "")
    caption(button, `Upgrade: {PRICE} {GIVES}`, 4, "Word")
end
finish(heart)
=== server
--use player
--use rootof
--use gap
--use tell
--use happened
local TweenService = game:GetService("TweenService")
local BANK, LEVEL = NAME .. "Bank", NAME .. "Level"     -- two numbers on each player
local function level(player) return player:GetAttribute(LEVEL) or 0 end
local function collect(player)
    local bank = player:GetAttribute(BANK) or 0
    if bank == 0 then return end
    player:SetAttribute(BANK, 0)
    player:SetAttribute(GIVES, (player:GetAttribute(GIVES) or 0) + bank)
    tell(player, `+{bank} {GIVES}`)
    happened(player)
end
--if !auto
local ready = {}
heart.Touched:Connect(function(hit)
    local player = playerOf(hit)
    if not player or gap(player, heart) > 6 or time() < (ready[player] or 0) then return end
    ready[player] = time() + .5
    collect(player)
end)
Players.PlayerRemoving:Connect(function(player) ready[player] = nil end)
--end
--if upgrades
block[NAME .. "Upgrade"].Prompt.Triggered:Connect(function(player)
    local now = level(player)
    if now >= UPGRADES then return tell(player, "This is the best it can be") end
    local price, coins = PRICE * (now + 1), player:GetAttribute(GIVES) or 0
    if coins < price then return tell(player, `The next upgrade costs {price} {GIVES}`) end
    player:SetAttribute(GIVES, coins - price)
    player:SetAttribute(LEVEL, now + 1)
    --if better=worth
    tell(player, `Level {now + 1}: each {WHAT} is worth {WORTH * (now + 2)} now`)
    --else
    tell(player, `Level {now + 1}: it works faster now`)
    --end
end)
--end
local function join(player)
    player:SetAttribute(BANK, player:GetAttribute(BANK) or 0)
    player:SetAttribute(LEVEL, player:GetAttribute(LEVEL) or 0)
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
local drop = block.Drop
local top = drop.Position
local belt = block.Belt.Position + Vector3.new(0, 1.3, 0)
local start, finish = heart.CFrame:PointToWorldSpace(Vector3.new(-12.6, 1.9, -11)), heart.CFrame:PointToWorldSpace(Vector3.new(2.6, 1.9, -11))
while true do
    local pace = EVERY
    --if better=speed
    for _, player in Players:GetPlayers() do pace = math.min(pace, EVERY / (1 + level(player) * .5)) end
    --end
    drop.Position = top
    drop.Transparency = 0
    TweenService:Create(drop, TweenInfo.new(pace * .25, Enum.EasingStyle.Quad, Enum.EasingDirection.In), {Position = start}):Play()
    task.wait(pace * .25)
    TweenService:Create(drop, TweenInfo.new(pace * .65, Enum.EasingStyle.Linear), {Position = finish}):Play()
    task.wait(pace * .65)
    drop.Transparency = 1
    for _, player in Players:GetPlayers() do
        --if better=worth
        player:SetAttribute(BANK, (player:GetAttribute(BANK) or 0) + WORTH * (level(player) + 1))
        --else
        player:SetAttribute(BANK, (player:GetAttribute(BANK) or 0) + WORTH)
        --end
        --if auto
        collect(player)
        --end
    end
    --if !auto
    local first = Players:GetPlayers()[1]           -- alone in the game he sees what is waiting for him
    if first then heart.Word.Line.Text = `Collect {first:GetAttribute(BANK)}` end
    --end
    task.wait(pace * .1)
end
