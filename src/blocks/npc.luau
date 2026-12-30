-- npc | a friendly figure: shopkeeper, guide, villager, quest giver, animal keeper
-- has | look in out gate react reward
-- says | list | Hello {name}! | the lines he says, one after the other. {name} is the player's name. Up to 8
-- talks | use near | use | use = the player presses a key at him, near = he speaks by himself when somebody comes close
-- waves | yes no | no | he waves when a player comes close
-- wanders | yes no | no | he walks about around his place
-- mark | yes no | no | a shining ! above his head until the player has talked to him
-- once | yes no | no | he gives his reward only once to each player
-- shirt | color | blue | colour of his clothes
-- thanks | text |  | what he says when the player has brought what he `needs`
=== build
local body, heart, head = figure("Body", SIZE, rgb(240, 194, 156), SHIRT, INK)
make("Humanoid", body, {DisplayName = if LABEL ~= "" then LABEL else NAME, RequiresNeck = false})
local bubble = caption(head, "", 3.2 * SIZE, "Speech")
bubble.Parent.Enabled = false
if MARK then
    local sign = caption(head, "!", 4.6 * SIZE, NAME .. "Mark")
    sign.TextColor3, sign.BackgroundTransparency = rgb(255, 210, 60), 1
    sign.Parent.Size = UDim2.fromOffset(60, 60)
end
if TALKS == "use" then prompt(heart, "Talk", if LABEL ~= "" then LABEL else NAME) end
if LABEL == "" then caption(head, NAME, 2.1 * SIZE, "Title") end
LABEL, SIZE = LABEL, 1
finish(heart)
=== server
--use player
--use rootof
--use gap
--if message|needs
--use tell
--end
--use happened
local body = block.Body
local bubble = body.Head.Speech
local place = heart.CFrame
local shoulder = body.Torso["Right Shoulder"]
local rest = shoulder.C0
local at, met, turn = {}, {}, 0
local function speak(text)
    turn += 1
    local mine = turn
    bubble.Line.Text = text
    bubble.Enabled = true
    task.delay(4, function() if mine == turn then bubble.Enabled = false end end)
end
local function face(player)
    local root = rootOf(player)
    if root then body:PivotTo(CFrame.lookAt(heart.Position, Vector3.new(root.Position.X, heart.Position.Y, root.Position.Z))) end
end
local function talk(player)
    if not player then return end
    --if !wanders
    face(player)
    --end
    --if needs
    local have = player:GetAttribute(NEEDS) or 0
    if have >= AMOUNT then
        --if takes
        player:SetAttribute(NEEDS, have - AMOUNT)
        --end
        speak((THANKS:gsub("{name}", player.DisplayName)))
        happened(player)
        return
    end
    --end
    local i = (at[player] or 0) % #SAYS + 1
    at[player] = i
    speak((SAYS[i]:gsub("{name}", player.DisplayName)))
    --if mark
    body.Head[NAME .. "Mark"].Enabled = false
    --end
    --if !needs
    if i == #SAYS then                              -- he has said it all
        --if once
        if met[player] then return end
        met[player] = true
        --end
        happened(player)
    end
    --end
end
Players.PlayerRemoving:Connect(function(player) at[player], met[player] = nil, nil end)
block.Go.Event:Connect(talk)
--if talks=use
heart.Prompt.Triggered:Connect(talk)
--end
--if waves
local function wave()
    for i = 1, 24 do
        shoulder.C0 = rest * CFrame.Angles(0, 0, math.rad(140 + math.sin(i * .8) * 25))
        task.wait(.07)
    end
    shoulder.C0 = rest
end
--end
--if wanders
task.spawn(function()
    local dice = Random.new()
    local hips = {body.Torso["Left Hip"], body.Torso["Right Hip"]}
    local still = {hips[1].C0, hips[2].C0}
    while true do
        local goal = place * CFrame.new(dice:NextNumber(-10, 10), 0, dice:NextNumber(-7, 7))
        local from, way = heart.Position, goal.Position - heart.Position
        for step = 1, math.floor(way.Magnitude / .25) do
            body:PivotTo(CFrame.lookAt(from + way.Unit * step * .25, from + way * 2))
            for i, hip in hips do hip.C0 = still[i] * CFrame.Angles(math.sin(step * .35) * (if i == 1 then .6 else -.6), 0, 0) end
            task.wait(.04)
        end
        for i, hip in hips do hip.C0 = still[i] end
        task.wait(dice:NextNumber(1, 3))
    end
end)
--end
--if talks=near or waves
local close = {}
while task.wait(.2) do
    for _, player in Players:GetPlayers() do
        local now = gap(player, heart) <= 11
        if now and not close[player] then
            --if waves
            task.spawn(wave)
            --if !wanders
            face(player)
            --end
            --end
            --if talks=near
            talk(player)
            --end
        end
        close[player] = now or nil
    end
end
--end
