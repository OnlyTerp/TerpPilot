-- quest | a goal with a counter on the screen, like 3 / 10 crystals, and what happens when it is reached
-- has | in out react reward
-- text | text | Collect | the words in front of the counter
-- counts | item |  | the number that is watched, like Crystals. Empty = it counts how often linked blocks set it off
-- target | 1..100000 | 5 | how many
-- bar | yes no | no | a bar that fills up
-- done | text | Done! | the text when it is reached
-- again | yes no | no | yes = it starts over each time it is reached, for things like every fifth coin (only without `counts`)
-- begins | once signal | once | signal = it only shows after a linked block sets it off (needs `counts`)
=== build
local line = screenLabel(NAME, UDim2.new(0, 12, .3, 0), v2(0, 0), UDim2.fromScale(.24, .07), `{TEXT} 0/{TARGET}`)
if BAR then
    local back = make("Frame", line, {Name = "Back", AnchorPoint = v2(.5, 0), Position = UDim2.new(.5, 0, 1, 10), Size = UDim2.new(1, 20, 0, 10), BackgroundColor3 = INK})
    make("UICorner", back, {CornerRadius = UDim.new(.5, 0)})
    make("UICorner", make("Frame", back, {Name = NAME .. "Fill", Size = UDim2.fromScale(.03, 1), BackgroundColor3 = rgb(110, 220, 130)}), {CornerRadius = UDim.new(.5, 0)})
end
if BEGINS == "signal" then line.Visible = false end
=== server
local Players = game:GetService("Players")
--if message
--use tell
--end
--use happened
local HAS = NAME .. "Has"                           -- how far each player is
local over = {}
--if counts
--if again
local from = {}                                     -- what he had when this round began
--end
--end
local function check(player, n)
    if over[player] then return end
    player:SetAttribute(HAS, math.min(n, TARGET))
    if n >= TARGET then
        over[player] = true
        happened(player)
        --if again
        task.wait(1.5)
        over[player] = nil
        player:SetAttribute(HAS, 0)
        --if counts
        from[player] = player:GetAttribute(COUNTS) or 0
        --end
        --end
    end
end
local function join(player)
    player:SetAttribute(HAS, 0)
    --if counts
    --if again
    local function look()
        local has = player:GetAttribute(COUNTS) or 0
        from[player] = math.min(from[player] or 0, has)
        check(player, has - from[player])
    end
    --else
    local function look() check(player, player:GetAttribute(COUNTS) or 0) end
    --end
    player:GetAttributeChangedSignal(COUNTS):Connect(look)
    look()
    --end
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
Players.PlayerRemoving:Connect(function(player) over[player] = nil end)
block.Go.Event:Connect(function(player)
    --if begins=signal
    if player then player:SetAttribute(NAME .. "On", true) end
    --else
    --if !counts
    for _, one in if player then {player} else Players:GetPlayers() do check(one, (one:GetAttribute(HAS) or 0) + 1) end
    --end
    --end
end)
=== client
local player = game:GetService("Players").LocalPlayer
local line = player:WaitForChild("PlayerGui"):WaitForChild(NAME .. "Gui"):WaitForChild(NAME)
local function show()
    local n = player:GetAttribute(NAME .. "Has") or 0
    line.Text = if n >= TARGET then DONE else `{TEXT} {n}/{TARGET}`
    --if bar
    line.Back:FindFirstChild(NAME .. "Fill").Size = UDim2.fromScale(math.max(.03, n / TARGET), 1)
    --end
    --if begins=signal
    line.Visible = player:GetAttribute(NAME .. "On") == true
    --end
end
player.AttributeChanged:Connect(show)
show()
