-- The server script of the ready course.
local root = script.Parent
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
