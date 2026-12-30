-- Reads what a repair has to know from the open place, in Edit: the scripts with their text and what stands around them.
-- Changes nothing. q.names: words that make a script matter more when there is too much to read it all.
local http, editor = game:GetService('HttpService'), game:GetService('ScriptEditorService')
if game:GetService('RunService'):IsRunning() then return 'TP:playing' end
local MOST, ROOM = 3000, 240000
local nodes, scripts, index, queue = {}, {}, {}, {}
local function plain(v)
    local t = typeof(v)
    if t == 'boolean' or t == 'number' then return v end
    if t == 'string' then return v:sub(1, 80) end
    if t == 'EnumItem' then return v.Name end
    return nil
end
local SHOW = {
    BasePart = {'Anchored', 'CanCollide', 'CanTouch', 'Transparency'}, ValueBase = {'Value'}, LayerCollector = {'Enabled', 'ResetOnSpawn'}, GuiObject = {'Visible'},
    TextLabel = {'Text'}, TextButton = {'Text', 'Active'}, TextBox = {'Text'}, ProximityPrompt = {'Enabled', 'HoldDuration', 'MaxActivationDistance'},
    ClickDetector = {'MaxActivationDistance'}, Tool = {'Enabled', 'RequiresHandle'}, Sound = {'Volume', 'Looped'}, ParticleEmitter = {'Enabled'}, Light = {'Enabled'}, BaseScript = {'Enabled', 'RunContext'},
}
local function shown(x)
    local list = {}
    for class, keys in SHOW do
        if x:IsA(class) then
            for _, k in keys do
                local ok, v = pcall(function() return plain(x[k]) end)
                if ok and v ~= nil then list[k] = v end
            end
        end
    end
    for k, v in x:GetAttributes() do if plain(v) ~= nil then list['@' .. k] = plain(v) end end
    return if next(list) then list else nil
end
for _, name in {'Workspace', 'ServerScriptService', 'ReplicatedStorage', 'ServerStorage', 'StarterPlayer', 'StarterGui', 'StarterPack', 'ReplicatedFirst', 'Players', 'Lighting', 'Teams', 'SoundService'} do
    local x = game:GetService(name)
    table.insert(nodes, {0, x.Name, x.ClassName})
    index[x] = #nodes
    table.insert(queue, x)
end
local at, left = 1, 0
while queue[at] do                              -- what is near the top first, so that a large map does not push out its scripts
    local x = queue[at]
    at += 1
    for _, child in x:GetChildren() do
        local code = child:IsA('LuaSourceContainer')
        if #nodes >= MOST and not code then left += 1 continue end
        table.insert(nodes, {index[x], child.Name, child.ClassName, shown(child)})
        index[child] = #nodes
        table.insert(queue, child)
        if code then table.insert(scripts, {x = child, node = #nodes}) end
    end
end
for _, s in scripts do
    s.text, s.rank = editor:GetEditorSource(s.x), 0
    for _, name in q.names do
        if s.x.Name == name then s.rank += 5 end
        if s.text:find(name, 1, true) then s.rank += 1 end
    end
end
table.sort(scripts, function(a, b) return if a.rank ~= b.rank then a.rank > b.rank else a.node < b.node end)
local out, used = {}, 0
for _, s in scripts do
    used += #s.text
    table.insert(out, {node = s.node, id = s.x:GetDebugId(32), source = if used <= ROOM and #s.text <= 60000 then s.text else nil, long = #s.text})
end
return 'TP:scan:' .. http:JSONEncode({nodes = nodes, scripts = out, left = left})
