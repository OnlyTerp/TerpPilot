-- leaderboard | a board that ranks the players in this server, and the same numbers in Roblox's own list at the top right
-- has | look
-- shows | items | Coins | the numbers in the list, up to 4. The first one decides the rank
-- top | 1..12 | 5 | how many players are on the board
-- title | text | Top players | its heading
-- low | yes no | no | yes = the smallest number is the best, for times
=== build
local heart = part("Board", v3(14, 9, .8), v3(0, 7, 0), INK, "Wood")
for _, x in {-1, 1} do part("Post", v3(1, 12, 1.2), v3(x * 7.4, 6, 0), COLOR, "Metal") end
part("Beam", v3(15.8, 1, 1.4), v3(0, 12, 0), COLOR, "Metal")
local face = make("SurfaceGui", heart, {Name = "Face", Face = "Back", CanvasSize = v2(700, 450), LightInfluence = 0})
make("TextLabel", face, {Name = "Title", Size = UDim2.fromScale(1, .18), BackgroundTransparency = 1, TextColor3 = COLOR, Font = "GothamBold", TextScaled = true, Text = TITLE})
make("TextLabel", face, {Name = "Rows", Position = UDim2.fromScale(.05, .2), Size = UDim2.fromScale(.9, .76), BackgroundTransparency = 1, TextColor3 = CREAM, Font = "GothamBold", TextSize = math.min(48, 320 // TOP), TextYAlignment = "Top", Text = "Nobody yet"})
finish(heart)
=== server
local Players = game:GetService("Players")
local rows = heart.Face.Rows
local function show()
    local list = Players:GetPlayers()
    table.sort(list, function(a, b)
        local x, y = a:GetAttribute(SHOWS[1]) or 0, b:GetAttribute(SHOWS[1]) or 0
        --if low
        if x == 0 or y == 0 then return x > y end    -- no time yet: last
        return x < y
        --else
        return x > y
        --end
    end)
    local lines = {}
    for i = 1, math.min(#list, TOP) do table.insert(lines, `{i}. {list[i].DisplayName}: {list[i]:GetAttribute(SHOWS[1]) or 0}`) end
    rows.Text = table.concat(lines, "\n")
end
local function join(player)
    local stats = player:FindFirstChild("leaderstats") or Instance.new("Folder")
    stats.Name = "leaderstats"
    stats.Parent = player
    for _, name in SHOWS do
        if not stats:FindFirstChild(name) then      -- the script Numbers keeps it equal to the number on the player
            local value = Instance.new("NumberValue")
            value.Name = name
            value.Value = player:GetAttribute(name) or 0
            value.Parent = stats
        end
    end
    player:GetAttributeChangedSignal(SHOWS[1]):Connect(show)
    show()
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
Players.PlayerRemoving:Connect(function() task.delay(.2, show) end)
