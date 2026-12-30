-- Puts a checked list of instances into the open place, as one undo step, and reads it back. q is data, written by studiowish.py:
-- nothing here runs a line that a model wrote. The rehearsal uses this very file, so what was tried is what arrives.
local history = game:GetService('ChangeHistoryService')
local editor = game:GetService('ScriptEditorService')
local made = {}
local function at(ref)
    if type(ref) == 'number' then return made[ref] end
    local x = game
    for i, step in ref do
        local found, n = nil, 0
        if i == 1 then found = game:GetService(step[1]) else
            for _, child in x:GetChildren() do
                if child.Name == step[1] then
                    n += 1
                    if n == step[2] then found = child break end
                end
            end
        end
        if not found then return nil end
        x = found
    end
    return x
end
local function value(v)
    if type(v) ~= 'table' then return v end
    local t, a, b, c, d = v[1], v[2], v[3], v[4], v[5]
    if t == 'V3' then return Vector3.new(a, b, c) elseif t == 'V2' then return Vector2.new(a, b) elseif t == 'C3' then return Color3.new(a, b, c)
    elseif t == 'CF' then return CFrame.new(table.unpack(v, 2)) elseif t == 'U2' then return UDim2.new(a, b, c, d) elseif t == 'U1' then return UDim.new(a, b)
    elseif t == 'E' then return Enum[a][b] elseif t == 'NR' then return NumberRange.new(a, b)
    elseif t == 'NS' then
        local points = {}
        for i = 2, #v do table.insert(points, NumberSequenceKeypoint.new(v[i][1], v[i][2], v[i][3])) end
        return NumberSequence.new(points)
    elseif t == 'CS' then
        local points = {}
        for i = 2, #v do table.insert(points, ColorSequenceKeypoint.new(v[i][1], Color3.new(v[i][2], v[i][3], v[i][4]))) end
        return ColorSequence.new(points)
    elseif t == 'F' then
        if a:sub(1, 5) == 'enum:' then return Font.fromEnum(Enum.Font[a:sub(6)]) end
        return Font.new(a, Enum.FontWeight[b], Enum.FontStyle[c])
    elseif t == 'PP' then return PhysicalProperties.new(a, b, c, d, v[6]) elseif t == 'R' then return at(a) end
    return nil
end
local function near(x, y)
    if typeof(x) ~= typeof(y) then return false end
    if typeof(x) == 'number' then return x == y or math.abs(x - y) <= 1e-3 * math.max(1, math.abs(x)) end
    if typeof(x) == 'Vector3' then return (x - y).Magnitude <= 2e-3 * math.max(1, x.Magnitude) end
    if typeof(x) == 'CFrame' then return (x.Position - y.Position).Magnitude < .02 and x.LookVector:Dot(y.LookVector) > .9999 and x.UpVector:Dot(y.UpVector) > .9999 end
    if typeof(x) == 'Color3' then return math.abs(x.R - y.R) + math.abs(x.G - y.G) + math.abs(x.B - y.B) < .015 end
    if typeof(x) == 'UDim2' or typeof(x) == 'UDim' or typeof(x) == 'Vector2' or typeof(x) == 'EnumItem' or typeof(x) == 'string' or typeof(x) == 'boolean' or typeof(x) == 'Instance' then return x == y end
    return true                                 -- sequences, fonts: Studio rounds them its own way
end
-- Places before joints: a joined part takes the others along when it is moved
local function source(x) local ok, text = pcall(function() return editor:GetEditorSource(x) end) return if ok then text else x.Source end
local function setSource(x, text)
    x.Source = text
end
local function fill(x, props, links)
    local function link(v) return type(v) == 'table' and v[1] == 'R' end
    for k, v in props do
        if link(v) == links and k ~= 'Name' and k ~= 'Part0' and k ~= 'Part1' then x[k] = value(v) end
    end
    if links then for _, k in {'Part0', 'Part1'} do if props[k] then x[k] = value(props[k]) end end end
end
local wrong
local function holds()                          -- read it all back
    for _, op in q.ops do
        if op.op == 'cut' then continue end
        local x = if op.op == 'new' then made[op.id] else at(op.at)
        if not x or not x:IsDescendantOf(game) then wrong = op.name return false end
        if op.source and source(x) ~= op.source then wrong = op.name .. ' (its script)' return false end
        for k, v in op.props do
            if not near(value(v), x[k]) then wrong = op.name .. '.' .. k return false end
        end
    end
    return true
end
if game:GetService('RunService'):IsRunning() then return 'TP:playing' end
if q.clean then
    if game.PlaceId ~= 0 or game.GameId ~= 0 then return 'TP:local' end
    for _, name in q.clean do
        if game:GetService(name):FindFirstChildWhichIsA('LuaSourceContainer',true) then return 'TP:saves' end
    end
end
for _, op in q.ops do                           -- what is to change has to be as it was left
    if op.op ~= 'new' then
        local x = at(op.at)
        if not x then return 'TP:moved' end
        if op.was and source(x) ~= op.was then return 'TP:moved' end
        for k, v in op.old or {} do if not near(value(v), x[k]) then return 'TP:moved' end end
    end
end
if q.fresh then
    for _, ref in q.fresh do if at(ref) then return 'TP:taken' end end
end
local recording = history:TryBeginRecording(q.mark)
if not recording then return 'TP:busy' end
local ok, why = pcall(function()
    local gone = {}
    for _, op in q.ops do if op.op == 'cut' then table.insert(gone, at(op.at)) end end
    local late = {}
    for _, op in q.ops do
        if op.op == 'new' then
            local x = Instance.new(op.class)
            x.Name = op.name
            made[op.id] = x
            fill(x, op.props, false)
            for k, v in op.attrs do x:SetAttribute(k, value(v)) end
            for _, t in op.tags do x:AddTag(t) end
            if op.source then setSource(x, op.source) end
        elseif op.op == 'set' then
            local x = at(op.at)
            table.insert(late, {x, op})
        end
    end
    for _, op in q.ops do if op.op == 'new' then made[op.id].Parent = at(op.up) end end
    for _, op in q.ops do if op.op == 'new' then fill(made[op.id], op.props, true) end end
    for _, item in late do
        local x, op = item[1], item[2]
        fill(x, op.props, false) fill(x, op.props, true)
        for k, v in op.attrs or {} do x:SetAttribute(k, value(v)) end
        if op.source then setSource(x, op.source) end
    end
    for _, x in gone do x.Parent = nil end      -- not Destroy: Undo has to bring it back
    assert(holds(), 'readback')
end)
history:FinishRecording(recording, if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
return if ok then 'TP:built:' .. q.mark else 'TP:unlike:' .. tostring(wrong or why):sub(1, 160)
