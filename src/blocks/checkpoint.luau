-- checkpoint | a flag or pad where players come back after they die
-- has | look out react
-- style | flag pad arch | flag | what it looks like
-- count | 1..8 | 1 | how many
-- lit | color | green | its colour once the player has reached it
=== build
local heart
for i = 1, COUNT do
    local at = v3(SPOTS[i][1], SPOTS[i][2], SPOTS[i][3])
    local pad = part(NAME .. i, v3(6, .5, 6), at + v3(0, .25, 0), COLOR, "Neon")
    if STYLE == "flag" then
        part("Pole", v3(.4, 8, .4), at + v3(-2.6, 4, -2.4), INK, "Metal", {CanCollide = false})
        part("Flag" .. i, v3(3, 1.8, .2), at + v3(-1, 7, -2.4), COLOR, "Fabric", {CanCollide = false})
    elseif STYLE == "arch" then
        for _, x in {-1, 1} do part("Post", v3(.8, 9, .8), at + v3(x * 3.4, 4.5, 0), INK, "Metal") end
        part("Flag" .. i, v3(7.6, 1.6, .8), at + v3(0, 9.4, 0), COLOR, "SmoothPlastic")
    end
    if GLOW and i > 1 then make("PointLight", pad, {Name = "Glow", Color = COLOR, Range = 14, Brightness = 2}) end
    heart = heart or pad
end
finish(heart)
=== server
--use player
--use rootof
--use gap
--if message
--use tell
--end
--use happened
local function reached(player, i)
    if (player:GetAttribute("Checkpoint") or 0) >= BEFORE + i then return end
    player:SetAttribute("Checkpoint", BEFORE + i)
    for _, name in {NAME .. i, "Flag" .. i} do
        local p = block:FindFirstChild(name)
        if p then p.Color = LIT end
    end
    local flag = block:FindFirstChild("Flag" .. i)
    if flag then flag:SetAttribute("Motion", "wave") end
    happened(player)
end
for i = 1, COUNT do
    local pad = block[NAME .. i]
    pad.Touched:Connect(function(hit)
        local player = playerOf(hit)
        if player and gap(player, pad) < 6 then reached(player, i) end
    end)
end
local function join(player)
    player.CharacterAdded:Connect(function(body)
        local i = (player:GetAttribute("Checkpoint") or 0) - BEFORE
        if i < 1 or i > COUNT then return end       -- none yet, or one of another row
        body:WaitForChild("HumanoidRootPart")
        task.wait(.1)                               -- after Roblox has put him on the spawn
        body:PivotTo(block[NAME .. i].CFrame + Vector3.new(0, 4, 0))
    end)
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
