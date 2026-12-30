-- display | something on the player's screen: his health, a number like Coins, a line of text, how many players are here
-- has | in
-- shows | health number text players speed | number | what it shows
-- number | item | Coins | which number, for shows = number
-- text | text |  | the text, or the word in front of the number
-- style | words bar hearts | words | bar and hearts are for health
-- place | top topleft topright bottom left right | topleft | where on the screen
-- color | color | white | its colour
-- pops | yes no | no | it grows for a moment each time the number goes up
-- below | 0..100 | 0 | it flashes red when this percent of health or less is left, 0 = never
-- warns | 0..100 | 0 | health only: it is yellow when this percent or less is left, 0 = never. With `below` it is yellow first and red at the end
-- fades | 0..120 | 0 | it fades away after this many seconds, 0 = it stays
-- begins | once signal | once | signal = it shows only when a linked block sets it off
=== build
local spots = {top = {.5, .1, .5}, topleft = {.01, .1, 0}, topright = {.99, .16, 1}, bottom = {.5, .86, .5}, left = {.01, .45, 0}, right = {.99, .45, 1}}
local spot = spots[PLACE]
local line = screenLabel(NAME, UDim2.fromScale(spot[1], spot[2]), v2(spot[3], 0), UDim2.fromScale(if SHOWS == "text" then .4 else .22, if SHOWS == "text" then .1 else .07), TEXT)
line.TextColor3 = COLOR
if STYLE == "bar" then
    line.Text, line.BackgroundTransparency = "", 1
    local back = make("Frame", line, {Name = "Back", Size = UDim2.fromScale(1, 1), BackgroundColor3 = INK})
    make("UICorner", back, {CornerRadius = UDim.new(.5, 0)})
    make("UICorner", make("Frame", back, {Name = NAME .. "Fill", Size = UDim2.fromScale(1, 1), BackgroundColor3 = COLOR}), {CornerRadius = UDim.new(.5, 0)})
end
if BEGINS == "signal" then line.Visible = false end
=== server
--if begins=signal
block.Go.Event:Connect(function(player)
    for _, one in if player then {player} else game:GetService("Players"):GetPlayers() do one:SetAttribute(NAME .. "Shown", (one:GetAttribute(NAME .. "Shown") or 0) + 1) end
end)
--end
=== client
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local player = Players.LocalPlayer
local line = player:WaitForChild("PlayerGui"):WaitForChild(NAME .. "Gui"):WaitForChild(NAME)
local fill = line:FindFirstChild(NAME .. "Fill", true)
local usual, size, last = COLOR, line.Size, 0
--if shows=health
local function show()
    local human = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
    if not human then return end
    local part = math.clamp(human.Health / human.MaxHealth, 0, 1)
    --if style=bar
    TweenService:Create(fill, TweenInfo.new(.2), {Size = UDim2.fromScale(part, 1)}):Play()
    --end
    --if style=hearts
    line.Text = string.rep("❤", math.ceil(part * 5)) .. string.rep("♡", 5 - math.ceil(part * 5))
    --end
    --if style=words
    line.Text = `{TEXT} {math.ceil(human.Health)}`
    --end
end
local function watch(body)
    body:WaitForChild("Humanoid").HealthChanged:Connect(show)
    show()
end
player.CharacterAdded:Connect(watch)
if player.Character then watch(player.Character) end
--if warns
local plain = COLOR
local function level()
    local human = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
    usual = if human and human.Health <= human.MaxHealth * WARNS / 100 then Color3.fromRGB(255, 214, 60) else plain
    --if style=bar
    fill.BackgroundColor3 = usual
    --else
    line.TextColor3 = usual
    --end
end
--end
--if warns and !below
task.spawn(function() while task.wait(.3) do level() end end)
--end
--if below
task.spawn(function()
    local red = false
    while task.wait(.3) do
        local human = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
        --if warns
        level()
        --end
        red = human ~= nil and human.Health <= human.MaxHealth * BELOW / 100 and not red
        --if style=bar
        fill.BackgroundColor3 = if red then Color3.fromRGB(255, 40, 40) else usual
        --else
        line.TextColor3 = if red then Color3.fromRGB(255, 40, 40) else usual
        --end
    end
end)
--end
--end
--if shows=number
local function show()
    local n = player:GetAttribute(NUMBER) or 0
    line.Text = `{TEXT} {n}`
    --if pops
    if n > last then TweenService:Create(line, TweenInfo.new(.15, Enum.EasingStyle.Back, Enum.EasingDirection.Out, 0, true), {Size = UDim2.new(size.X.Scale * 1.3, 0, size.Y.Scale * 1.4, 0)}):Play() end
    --end
    last = n
end
player:GetAttributeChangedSignal(NUMBER):Connect(show)
show()
--end
--if shows=players
local function show() line.Text = `{TEXT} {#Players:GetPlayers()}` end
Players.PlayerAdded:Connect(show)
Players.PlayerRemoving:Connect(function() task.delay(.2, show) end)
show()
--end
--if shows=speed
task.spawn(function()
    while task.wait(.2) do
        local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
        if root then line.Text = `{TEXT} {math.floor(root.AssemblyLinearVelocity.Magnitude + .5)}` end
    end
end)
--end
--if fades
local function away()
    task.wait(FADES)
    TweenService:Create(line, TweenInfo.new(.8), {TextTransparency = 1, BackgroundTransparency = 1}):Play()
    task.wait(.8)
    line.Visible = false
end
--if begins=once
task.spawn(away)
--end
--end
--if begins=signal
player:GetAttributeChangedSignal(NAME .. "Shown"):Connect(function()
    line.Visible, line.TextTransparency, line.BackgroundTransparency = true, 0, .2
    --if fades
    away()
    --end
end)
--end
