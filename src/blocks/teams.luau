-- teams | two to four teams with their own colours and places to start
-- has | look out react
-- teams | teams | Red, Blue | names of two to four teams. A name that is a colour gets that colour
-- choose | auto pads | auto | auto = new players are shared out evenly, pads = a player steps on the pad of the team he wants
=== build
local heart
for i, name in TEAMS do
    make("Team", game.Teams, {Name = name, TeamColor = TEAM_COLORS[i], AutoAssignable = false})
    local x = (i - (#TEAMS + 1) / 2) * 12
    local pad = part(name .. "Pad", v3(9, .6, 9), v3(x, .3, 0), TINTS[i], "Neon")
    caption(pad, name, 5, "Word")
    part("Banner", v3(5, 6, .3), v3(x, 7, -4.6), TINTS[i], "Fabric")
    part("Pole", v3(.5, 10, .5), v3(x, 5, -5), INK, "Metal")
    heart = heart or pad
end
finish(heart)
=== server
--use player
--if message
--use tell
--end
--use happened
local Teams = game:GetService("Teams")
local function join(player, name)
    if player.Team == Teams[name] then return end
    player.Team = Teams[name]
    player.Neutral = false
    happened(player)
end
local function start(player)
    player.CharacterAdded:Connect(function(body)     -- he comes back on the pad of his team
        body:WaitForChild("HumanoidRootPart")
        task.wait(.1)
        if (player:GetAttribute("Checkpoint") or 0) > 0 then return end        -- a checkpoint he reached goes first
        if player.Team and block:FindFirstChild(player.Team.Name .. "Pad") then body:PivotTo(block[player.Team.Name .. "Pad"].CFrame + Vector3.new(0, 4, 0)) end
    end)
    --if choose=auto
    local least
    for _, name in TEAMS do
        if not least or #Teams[name]:GetPlayers() < #Teams[least]:GetPlayers() then least = name end
    end
    join(player, least)
    --end
end
Players.PlayerAdded:Connect(start)
for _, player in Players:GetPlayers() do start(player) end
--if choose=pads
for _, name in TEAMS do
    block[name .. "Pad"].Touched:Connect(function(hit)
        local player = playerOf(hit)
        if player then join(player, name) end
    end)
end
--end
