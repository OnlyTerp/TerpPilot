-- teleporter | a pad or portal that takes players to its exit or to another block
-- has | look in out gate react
-- style | pad portal | pad | what it looks like
-- to | name | none | the name of another block to come out at. none = it gets an exit pad of its own
-- twoway | yes no | no | the exit pad leads back
=== build
local function gate(name, at)
    local floor
    if STYLE == "portal" then
        for _, x in {-1, 1} do part("Post", v3(1.2, 10, 1.6), at + v3(x * 3.6, 5, 0), INK, "Slate") end
        part("Beam", v3(8.4, 1.2, 1.6), at + v3(0, 10.4, 0), INK, "Slate")
        floor = part(name, v3(6, 9.6, .6), at + v3(0, 5, 0), COLOR, "Neon", {CanCollide = false, Transparency = .25})
    else
        floor = part(name, v3(6, .5, 6), at + v3(0, .25, 0), COLOR, "Neon")
        for i = 0, 7 do
            make("Part", block, {Name = "Ring", Size = v3(3, .7, .7), CFrame = cf(at.X, at.Y, at.Z) * CFrame.Angles(0, math.rad(i * 45), 0) * cf(0, .35, 3.6), Color = CREAM, Material = "Neon", CanCollide = false})
        end
    end
    puffs(floor, "Swirl", "sparkles", 10)
    return floor
end
local heart = gate(NAME .. "In", v3(0, 0, 0))
if TO == "none" then gate(NAME .. "Out", v3(EXIT[1], EXIT[2], EXIT[3])) end
finish(heart)
=== server
--use player
--use rootof
--use gap
--if needs|message
--use tell
--end
--if needs
--use pay
--end
--use happened
local ready = {}
local function goal(back)
    if back then return heart.CFrame end
    --if to=none
    return block[NAME .. "Out"].CFrame
    --else
    return build[TO]:GetPivot()
    --end
end
local function send(player, back)
    if not player or not rootOf(player) or time() < (ready[player] or 0) then return end
    --if needs
    if not back and not pay(player) then return end
    --end
    player.Character:FindFirstChildOfClass("Humanoid").Sit = false      -- out of a car or chair first
    ready[player] = time() + 1.5                    -- or the exit would send him straight back
    player.Character:PivotTo(CFrame.new(goal(back).Position + Vector3.new(0, 4.5, 0)))
    happened(player)
end
Players.PlayerRemoving:Connect(function(player) ready[player] = nil end)
heart.Touched:Connect(function(hit)
    local player = playerOf(hit)
    if player and gap(player, heart) < 6 then send(player, false) end
end)
--if twoway
block[NAME .. "Out"].Touched:Connect(function(hit)
    local player = playerOf(hit)
    if player and gap(player, block[NAME .. "Out"]) < 6 then send(player, true) end
end)
--end
block.Go.Event:Connect(function(player) send(player, false) end)
