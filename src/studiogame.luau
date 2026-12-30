-- Trusted functions for the server Script. Only the requested section is installed.
local root = script.Parent
-- kind: obby
local players = game:GetService('Players')
local beat = game:GetService('RunService').Heartbeat
local function start(pad)
    local function joined(player)
        local function spawnHere(character)
            local body = character:WaitForChild('HumanoidRootPart', 8)
            if not body or player.Character ~= character or character:GetAttribute('Stage') then return end
            local saved = player:GetAttribute('Checkpoint') or 0
            local at = if saved == 0 then pad else root['Jump' .. saved]
            character:PivotTo(CFrame.new(at.Position + Vector3.new(0, 4, 0)))
            character:SetAttribute('Stage', saved)
        end
        player.CharacterAdded:Connect(spawnHere)
        if player.Character then task.spawn(spawnHere, player.Character) end
    end
    players.PlayerAdded:Connect(joined)
    for _, player in players:GetPlayers() do joined(player) end
end
local function kill(floor)
    floor.Touched:Connect(function(hit)
        local human = hit.Parent and hit.Parent:FindFirstChildOfClass('Humanoid')
        if human then human.Health = 0 end
    end)
end
local function landing(pad)
    local stage = pad:GetAttribute('Number')
    if pad:GetAttribute('Moving') then
        local origin, elapsed = pad.Position, 0
        beat:Connect(function(dt)
            elapsed += dt
            pad.Position = origin + Vector3.new(2.5 * math.sin(elapsed * 1.7 + stage), 0, 0)
        end)
    end
    pad.Touched:Connect(function(hit)
        local character = hit.Parent
        local player = character and players:GetPlayerFromCharacter(character)
        if not player or character:GetAttribute('Stage') ~= stage - 1 then return end
        local human = character:FindFirstChildOfClass('Humanoid')
        if not human or human.Health <= 0 then return end
        character:SetAttribute('Stage', stage)
        if pad:GetAttribute('Checkpoint') then
            player:SetAttribute('Checkpoint', stage)
            pad.Material = Enum.Material.Neon
        end
        if pad:GetAttribute('Finish') then
            character:SetAttribute('Finished', true)
            pad.Sign.TextLabel.Text = 'Finished!'
        end
    end)
end
-- kind: door
local function open(button, door)
    local busy = false
    local closed, raised = door.Position, 0
    game:GetService('RunService').Heartbeat:Connect(function(dt)
        local height = math.clamp(raised + (if busy then 1 else -1) * dt * 32, 0, door.Size.Y)
        if height ~= raised then
            raised = height
            door.Position = closed + Vector3.new(0, raised, 0)
        end
    end)
    button.Touched:Connect(function(hit)
        if busy or not hit.Parent or not hit.Parent:FindFirstChildOfClass('Humanoid') then return end
        busy = true
        door.CanCollide, door.Transparency = false, 0.8
        task.wait(root:GetAttribute('Seconds'))
        door.CanCollide, door.Transparency = true, 0
        busy = false
    end)
end
-- kind: coin
local players = game:GetService('Players')
local function collect(coin)
    local function counter(player)
        local stats = Instance.new('Folder')
        stats.Name = 'leaderstats'
        local coins = Instance.new('IntValue')
        coins.Name, coins.Parent = 'Coins', stats
        stats.Parent = player
    end
    players.PlayerAdded:Connect(counter)
    for _, player in players:GetPlayers() do counter(player) end
    game:GetService('RunService').Heartbeat:Connect(function(dt)
        if coin.Transparency == 0 then
            coin.Orientation += Vector3.new(0, 100 * dt, 0)
        end
    end)
    coin.Touched:Connect(function(hit)
        local player = hit.Parent and players:GetPlayerFromCharacter(hit.Parent)
        if not player or coin.Transparency > 0 then return end
        coin.Transparency = 1
        player.leaderstats.Coins.Value += root:GetAttribute('Worth')
        task.wait(3)
        coin.Transparency = 0
    end)
end
-- kind: timer
local function countdown(clock)
    local duration = root:GetAttribute('Seconds')
    while root.Parent do
        for n = duration, 1, -1 do
            clock.Sign.TextLabel.Text = 'Round: ' .. n
            task.wait(1)
        end
        clock.Sign.TextLabel.Text = 'Time up!'
        task.wait(1)
    end
end
-- kind: shop
local function pretend(pad)
    local players = game:GetService('Players')
    local price = root:GetAttribute('Price')
    local label = pad.Sign.TextLabel
    label.Text = 'Glow: ' .. price .. ' play coins'
    pad.Touched:Connect(function(hit)
        local character = hit.Parent
        local player = character and players:GetPlayerFromCharacter(character)
        if not player or character:FindFirstChild('Glow') then return end
        local balance = player:GetAttribute('PlayCoins') or 100
        if balance < price then
            label.Text = 'Not enough play coins'
            return
        end
        player:SetAttribute('PlayCoins', balance - price)
        local glow = Instance.new('Highlight')
        glow.Name, glow.Parent = 'Glow', character
        label.Text = 'Glow on! ' .. (balance - price) .. ' play coins left'
    end)
end
-- kind: npc
local function patrol(bot)
    local speed = root:GetAttribute('Speed')
    local beat = game:GetService('RunService').Heartbeat
    local points = {root.Point1, root.Point2, root.Point3, root.Point4}
    local nextPoint, distance = 2, 0
    beat:Connect(function(dt)
        local target = points[nextPoint].Position + Vector3.new(0, 2.5, 0)
        local direction = target - bot.Position
        local remaining = vector.magnitude(direction)
        if remaining < 0.05 then
            nextPoint = nextPoint % #points + 1
            return
        end
        local step = math.min(speed * dt, remaining)
        distance += step
        local position = bot.Position + direction * (step / remaining)
        local frame = CFrame.lookAt(position, position + direction)
        local stride = math.sin(distance * 2.5) * 0.6
        bot.CFrame = frame
        root.Head.CFrame = frame * CFrame.new(0, 1.6, 0)
        root.Left.CFrame = frame * CFrame.new(-0.55, -1.7, stride)
        root.Right.CFrame = frame * CFrame.new(0.55, -1.7, -stride)
    end)
end
