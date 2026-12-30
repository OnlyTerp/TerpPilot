-- q comes only from the checked local plan. Never look up a selection or edit user scripts.
local history = game:GetService('ChangeHistoryService')
local spec = q.spec
local name = 'Pilot_obby'
local root = workspace:FindFirstChild(name)
local colors = {
    red = 0xef2020, orange = 0xff6200, blue = 0x2370de, green = 0x20bf77, yellow = 0xffdf35,
    gold = 0xffbd22, purple = 0x843cff, pink = 0xff71a0, black = 0x242736, white = 0xf2f7ff,
}
local function tint(key)
    local hex = colors[key]
    return Color3.fromRGB(math.floor(hex / 65536), math.floor(hex / 256) % 256, hex % 256)
end
local function part(label, color, x, y, z, w, h, d)
    local obj = Instance.new('Part')
    obj.Name, obj.Anchored = label, true
    obj.Size, obj.Position = Vector3.new(w, h, d), Vector3.new(x, y, z)
    obj.Color = tint(color)
    obj.Parent = root
    return obj
end
local function sign(base, text)
    local tag = Instance.new('BillboardGui')
    tag.Name, tag.Size = 'Sign', UDim2.fromOffset(200, 42)
    tag.StudsOffset = Vector3.new(0, 3, 0)
    local line = Instance.new('TextLabel')
    line.Size, line.TextScaled = UDim2.fromScale(1, 1), true
    line.BackgroundColor3, line.TextColor3 = tint('black'), tint('white')
    line.Text, line.Parent = text, tag
    tag.Parent = base
end
local function create()
    root = Instance.new('Model')
    root.Name = name
    root:SetAttribute('PilotId', q.id)
    part('Start', 'white', 0, 16, 0, 14, 1, 12)
    local z = 0
    for i, gap in spec.gaps do
        z -= 12 + gap
        local middle, last = i == math.ceil(spec.count / 2), i == spec.count
        local pad = part('Jump' .. i, if middle then 'green' elseif last then 'gold' else 'blue', 0, 16, z, 12, 1, 12)
        pad:SetAttribute('Number', i)
        pad:SetAttribute('Checkpoint', middle)
        pad:SetAttribute('Finish', last)
        if middle or last then sign(pad, if last then 'Finish' else 'Checkpoint') end
    end
    part('Hazard', 'red', 0, 8, z / 2, 42, 1, 32 - z)
    local behavior = Instance.new('Script')
    behavior.Name, behavior.Source = 'Behavior', q.program
    behavior.Parent = root
end
local function apply()
    local old = q.old
    if not old then create() end
    for i, gap in spec.gaps do
        local pad = root['Jump' .. i]
        local moves = i > spec.count - spec.moving
        if not old or moves ~= (i > old.count - old.moving) then pad:SetAttribute('Moving', moves) end
        if old and gap ~= old.gaps[i] then
            local extend = old.gaps[i] - gap
            pad.Size += Vector3.new(0, 0, extend)
            pad.Position += Vector3.new(0, 0, extend / 2)
        end
    end
    if spec.lava and (not old or not old.lava) then
        root.Hazard.Material, root.Hazard.Color = Enum.Material.CrackedLava, tint('orange')
    end
    for key, color in spec.colors do
        if not old or old.colors[key] ~= color then root[key].Color = tint(color) end
    end
    if not old then root.Parent = workspace end
end
local function matches(s)
    if not root or root.Parent ~= workspace or root:GetAttribute('PilotId') ~= q.id then return false end
    local behavior = root:FindFirstChild('Behavior')
    if not behavior or behavior.Source ~= q.program or not behavior.Enabled then return false end
    if q.old and game:GetService('ScriptEditorService'):GetEditorSource(behavior) ~= q.program then return false end
    for key, color in s.colors do
        if root[key].Color ~= tint(color) then return false end
    end
    local previous = root.Start
    for i, gap in s.gaps do
        local pad = root['Jump' .. i]
        local actual = previous.Position.Z - pad.Position.Z - (previous.Size.Z + pad.Size.Z) / 2
        if math.abs(actual - gap) > 0.01 or not pad.Anchored or not pad.CanCollide or pad.Position.Y ~= previous.Position.Y
            or pad:GetAttribute('Moving') ~= (i > s.count - s.moving) or pad:GetAttribute('Number') ~= i
            or pad:GetAttribute('Checkpoint') ~= (i == math.ceil(s.count / 2)) or pad:GetAttribute('Finish') ~= (i == s.count) then return false end
        previous = pad
    end
    return root.Hazard.Position.Y < previous.Position.Y and root.Hazard.CanTouch
        and (not s.lava or root.Hazard.Material == Enum.Material.CrackedLava)
end
if game.PlaceId ~= 0 or game.GameId ~= 0 or game:GetService('RunService'):IsRunning() then return 'TP:local' end
if not q.old or q.verify then
    for _, item in workspace:GetChildren() do
        if not ((q.verify and item == root) or item:IsA('Camera') or item:IsA('Terrain') or item:IsA('SpawnLocation') or (item.Name == 'Baseplate' and item:IsA('Part'))) then return 'TP:local' end
    end
    for _, container in {workspace, game:GetService('ServerScriptService'), game:GetService('StarterPlayer'), game:GetService('StarterGui'),
        game:GetService('StarterPack'), game:GetService('ReplicatedFirst'), game:GetService('ReplicatedStorage')} do
        for _, item in container:GetDescendants() do
            if item:IsA('LuaSourceContainer') and not (q.verify and root and item == root:FindFirstChild('Behavior')) then return 'TP:local' end
        end
    end
end
if q.old then
    local ok, same = pcall(matches, q.old)
    if not ok or not same then return 'TP:moved' end
end
do
    local starter = game:GetService('StarterPlayer')
    local g = workspace.Gravity
    if g <= 0 then return 'TP:range' end
    local height = if starter.CharacterUseJumpPower then starter.CharacterJumpPower ^ 2 / (2 * g) else starter.CharacterJumpHeight
    local reach = starter.CharacterWalkSpeed * 2 * math.sqrt(2 * height / g)
    for _, gap in spec.gaps do
        if reach < gap + 2.5 or reach > gap + 11 then return 'TP:range' end
    end
end
if q.verify then return 'TP:safe:' .. q.id end
local recording = history:TryBeginRecording(q.mark)
if not recording then return 'TP:busy' end
local ok, checked = pcall(function()
    apply()
    return matches(spec)
end)
local commit = ok and checked == true
history:FinishRecording(recording, if commit then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
return if commit then 'TP:built:' .. q.mark else 'TP:failed'
