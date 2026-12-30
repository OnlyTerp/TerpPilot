-- Read the character, never set it. The only Play mutation here is the local view.
local root = workspace:FindFirstChild('Pilot_obby')
if not root or root:GetAttribute('PilotId') ~= q.id then return 'TP:wait' end
local players = game:GetService('Players')
local list = players:GetPlayers()
if #list ~= 1 then return 'TP:wait' end
local player = list[1]
local character = player.Character
local body = character and character:FindFirstChild('HumanoidRootPart')
local human = character and character:FindFirstChildOfClass('Humanoid')
if not body or not human or not character:GetAttribute('Stage') then return 'TP:wait' end
local pos = body.Position
if q.camera then
    if player ~= players.LocalPlayer or game:GetService('UserInputService'):GetFocusedTextBox() then return 'TP:focus' end
    local camera = workspace.CurrentCamera
    camera.CameraType = Enum.CameraType.Scriptable
    camera.CFrame = CFrame.lookAt(pos + Vector3.new(0, 10, 13), pos + Vector3.new(0, 0, -7))
    return 'TP:aligned'
end
local stage = character:GetAttribute('Stage')
if human.Health <= 0 or stage > q.step or pos.Y < 16 then return 'TP:miss' end
if stage ~= q.step or human.FloorMaterial == Enum.Material.Air or math.abs(body.AssemblyLinearVelocity.Z) > 0.5 then return 'TP:wait' end
local pad = if stage == 0 then root.Start else root['Jump' .. stage]
if math.abs(pos.X - pad.Position.X) > pad.Size.X / 2 or math.abs(pos.Z - pad.Position.Z) > pad.Size.Z / 2 or pos.Y > 24 then return 'TP:miss' end
if stage >= math.ceil(q.count / 2) and player:GetAttribute('Checkpoint') ~= math.ceil(q.count / 2) then return 'TP:miss' end
if stage == q.count then return if character:GetAttribute('Finished') then 'TP:finish:' .. q.id else 'TP:miss' end
local target = root['Jump' .. (stage + 1)]
local edge = pad.Position.Z - pad.Size.Z / 2
local gap = edge - target.Position.Z - target.Size.Z / 2
local g = workspace.Gravity
local height = if human.UseJumpPower then human.JumpPower ^ 2 / (2 * g) else human.JumpHeight
return 'TP:ready:' .. table.concat({pos.Z - edge, pos.Z - target.Position.Z, gap, human.WalkSpeed, height, g}, ',')
