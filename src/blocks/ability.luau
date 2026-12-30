-- ability | something every player can do: jump again in the air, sprint, glide, dash, crouch, or dust under his feet when he lands
-- has | out react
-- what | doublejump sprint glide dash crouch landing | doublejump | landing = dust puffs up when he lands from high up
-- key | letter | LeftShift | the key for sprint, dash and crouch. Touch and controller get a button too
-- power | 1..200 | 30 | doublejump: speed upwards, 50 is as strong as the first jump. sprint: speed, 16 is walking. glide: how fast he sinks. dash: speed. landing: studs he has to fall
-- floats | 0..5 | 0 | doublejump: seconds he sinks slowly after the second jump, like gliding
-- stamina | 0..120 | 0 | sprint: seconds until he is out of breath, 0 = never. A bar shows it
=== build
if WHAT == "sprint" and STAMINA > 0 then
    local gui = make("ScreenGui", game.StarterGui, {Name = NAME .. "Gui", ResetOnSpawn = false})
    local back = make("Frame", gui, {Name = NAME .. "Bar", AnchorPoint = v2(.5, 1), Position = UDim2.fromScale(.5, .84), Size = UDim2.fromScale(.24, .025), BackgroundColor3 = INK})
    make("UICorner", back, {CornerRadius = UDim.new(.5, 0)})
    make("UICorner", make("Frame", back, {Name = NAME, Size = UDim2.fromScale(1, 1), BackgroundColor3 = rgb(120, 220, 110)}), {CornerRadius = UDim.new(.5, 0)})
end
if BURST ~= "none" then puffs(make("Part", store, {Name = NAME .. "Puff", Size = v3(1, 1, 1), Color = CREAM}), "Puff", BURST, 0) end
make("RemoteEvent", shared, {Name = NAME .. "Used"})
=== server
--use player
--if message
--use tell
--end
local used = game:GetService("ReplicatedStorage"):WaitForChild("@BUILD@")[NAME .. "Used"]
local last, breath = {}, {}
used.OnServerEvent:Connect(function(player, on)
    -- Moving is his own PC's work. The server only shows it to all, and keeps the speed of a sprint
    local body = player.Character
    local human = body and body:FindFirstChildOfClass("Humanoid")
    if not human or human.Health <= 0 or type(on) ~= "boolean" then return end
    --if what=sprint
    if on and (breath[player] or 1) <= 0 then return end
    human.WalkSpeed = if on then POWER else 16
    player:SetAttribute(NAME .. "On", on)
    --end
    if not on or time() < (last[player] or 0) then return end
    last[player] = time() + .15
    --if burst
    local feet = body.HumanoidRootPart:FindFirstChild("Puff")
    if not feet then
        feet = game:GetService("ServerStorage")["@BUILD@"][NAME .. "Puff"].Puff:Clone()
        feet.Parent = body.HumanoidRootPart
    end
    feet:Emit(18)
    --end
    --if sound
    block.Sound:Play()
    --end
    --if message
    tell(player, MESSAGE)
    --end
    block:SetAttribute("Times", (block:GetAttribute("Times") or 0) + 1)
    block.Did:Fire(player)
end)
Players.PlayerRemoving:Connect(function(player) last[player], breath[player] = nil, nil end)
--if stamina
while true do                                       -- his breath: 1 is full
    local dt = task.wait(.1)
    for _, player in Players:GetPlayers() do
        local on = player:GetAttribute(NAME .. "On")
        local now = math.clamp((breath[player] or 1) + (if on then -dt / STAMINA else dt / STAMINA / 2), 0, 1)
        breath[player] = now
        player:SetAttribute(NAME .. "Breath", now)
        if on and now == 0 then
            player:SetAttribute(NAME .. "On", false)
            local human = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
            if human then human.WalkSpeed = 16 end
        end
    end
end
--end
=== client
local player = game:GetService("Players").LocalPlayer
local used = game:GetService("ReplicatedStorage"):WaitForChild("@BUILD@"):WaitForChild(NAME .. "Used")
local function mine()
    local body = player.Character
    return body and body:FindFirstChildOfClass("Humanoid"), body and body:FindFirstChild("HumanoidRootPart")
end
--if what=doublejump
local UserInputService = game:GetService("UserInputService")
local again, left = false, 0
local function watch(body)
    body:WaitForChild("Humanoid").StateChanged:Connect(function(_, now)
        if now == Enum.HumanoidStateType.Landed then again = false end
        if now == Enum.HumanoidStateType.Jumping then left = time() end
    end)
end
player.CharacterAdded:Connect(watch)
if player.Character then watch(player.Character) end
UserInputService.JumpRequest:Connect(function()
    local human, root = mine()
    if not human or again or human.FloorMaterial ~= Enum.Material.Air or time() - left < .15 then return end
    again = true                                    -- one more until he lands
    root.AssemblyLinearVelocity = Vector3.new(root.AssemblyLinearVelocity.X, POWER, root.AssemblyLinearVelocity.Z)
    used:FireServer(true)
    --if floats
    while root.AssemblyLinearVelocity.Y > -4 and again do task.wait() end       -- up first, then he sinks slowly
    local stop = time() + FLOATS
    while again and time() < stop do
        root.AssemblyLinearVelocity = Vector3.new(root.AssemblyLinearVelocity.X, math.max(root.AssemblyLinearVelocity.Y, -4), root.AssemblyLinearVelocity.Z)
        task.wait()
    end
    --end
end)
--end
--if what=glide
local gliding = false
game:GetService("RunService").Heartbeat:Connect(function()
    local human, root = mine()
    if not human then return end
    local now = game:GetService("UserInputService"):IsKeyDown(Enum.KeyCode.Space) and root.AssemblyLinearVelocity.Y < -POWER
    if now then root.AssemblyLinearVelocity = Vector3.new(root.AssemblyLinearVelocity.X, -POWER, root.AssemblyLinearVelocity.Z) end
    if now and not gliding then used:FireServer(true) end
    if human.FloorMaterial ~= Enum.Material.Air then gliding = false elseif now then gliding = true end
end)
--end
--if what=landing
local high = nil
game:GetService("RunService").Heartbeat:Connect(function()
    local human, root = mine()
    if not human then return end
    if human.FloorMaterial == Enum.Material.Air then high = math.max(high or root.Position.Y, root.Position.Y)
    else
        if high and high - root.Position.Y >= POWER then used:FireServer(true) end
        high = nil
    end
end)
--end
--if what=sprint|dash|crouch
local Actions = game:GetService("ContextActionService")
Actions:BindAction(NAME, function(_, state)
    local human, root = mine()
    if not human then return end
    local down = state == Enum.UserInputState.Begin
    --if what=sprint
    used:FireServer(down)
    --end
    --if what=dash
    if down then
        local way = if human.MoveDirection.Magnitude > 0 then human.MoveDirection else root.CFrame.LookVector
        root.AssemblyLinearVelocity = way * POWER + Vector3.new(0, 8, 0)
        used:FireServer(true)
    end
    --end
    --if what=crouch
    human.CameraOffset = Vector3.new(0, if down then -1.5 else 0, 0)
    human.HipHeight = if down then .8 else 2
    human.WalkSpeed = if down then 8 else 16
    used:FireServer(down)
    --end
    return Enum.ContextActionResult.Pass
end, true, Enum.KeyCode[KEY], Enum.KeyCode.ButtonL3)
Actions:SetTitle(NAME, NAME)
--end
--if stamina
local bar = player:WaitForChild("PlayerGui"):WaitForChild(NAME .. "Gui"):WaitForChild(NAME .. "Bar"):WaitForChild(NAME)
player:GetAttributeChangedSignal(NAME .. "Breath"):Connect(function() bar.Size = UDim2.fromScale(player:GetAttribute(NAME .. "Breath"), 1) end)
--end
