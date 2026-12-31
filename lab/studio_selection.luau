-- In-memory Edit model for the Studio voice operations. No real place or network.
local game = {services={}, objects={}}
local selection = {items={}}
function selection:Get() return self.items end
function selection:Set(items) self.items = items end
game.services.Selection = selection
local Enum = {FinishRecordingOperation={Commit='Commit', Cancel='Cancel'}, Material={}}
for _, name in {'Neon','Glass','Wood','Plastic','Metal','Concrete','SmoothPlastic'} do
    Enum.Material[name] = {Name=name}
end
local function encode(value)
    if type(value) ~= 'table' then return if type(value) == 'string' then '"' .. value .. '"' else tostring(value) end
    local out = {}
    if #value > 0 then
        for _, item in value do table.insert(out, encode(item)) end
        return '[' .. table.concat(out, ',') .. ']'
    end
    for key, item in value do table.insert(out, '"' .. key .. '":' .. encode(item)) end
    return '{' .. table.concat(out, ',') .. '}'
end
game.services.HttpService = {JSONEncode=function(_, value) return encode(value) end}
local function vector(x, y, z) return {X=x, Y=y, Z=z} end
local Color3 = {}
function Color3.fromHex(code) return {ToHex=function() return code:gsub('^#','') end} end
local Instance = {}
function Instance.new(class)
    local obj = {ClassName=class, Name=class, id=tostring(#game.objects+1), Anchored=false, CanCollide=true,
        CanQuery=true, CanTouch=true, Massless=false, CastShadow=true, Transparency=.8, Reflectance=0,
        Material=Enum.Material.Plastic, Color=Color3.fromHex('808080')}
    if class == 'Part' then
        obj.Size, obj.Position, obj.Orientation, obj.BrickColor = vector(4, 1, 2), vector(0, 5, -12.5), vector(0, 90, 0), {Name='Dark grey'}
    elseif class ~= 'SpawnLocation' then
        for _, key in {'Anchored', 'CanCollide', 'CanQuery', 'CanTouch', 'Massless', 'CastShadow', 'Transparency', 'Reflectance', 'Material', 'Color'} do obj[key] = nil end
    end
    if class == 'Model' then
        function obj:GetExtentsSize() return vector(20, 12.25, 8) end
        function obj:GetPivot() return {Position=vector(1, 2, 3)} end
    end
    function obj:GetDescendants()
        local out = {}
        for _, other in game.objects do if other ~= self and other.Parent and other:IsDescendantOf(self) then table.insert(out, other) end end
        return out
    end
    function obj:GetDebugId() return self.id end
    function obj:IsA(kind) return self.ClassName == kind or self.ClassName == 'Part' and kind == 'BasePart' end
    function obj:GetFullName() return if self.Parent == game then self.Name else self.Parent:GetFullName() .. '.' .. self.Name end
    function obj:IsDescendantOf(other)
        return self.Parent == other or self.Parent ~= game and self.Parent:IsDescendantOf(other)
    end
    table.insert(game.objects, obj)
    return obj
end
function game:GetDescendants() return self.objects end
function game:FindService(name) return self.services[name] end
function game:GetService(name)
    if not self.services[name] then
        local service = Instance.new(name)
        service.Parent, self.services[name] = game, service
    end
    return self.services[name]
end
local history = {commits=0}
game.services.ChangeHistoryService = history
function history:TryBeginRecording(mark)
    assert(not self.open)
    self.open, self.before, self.count = mark, {}, #game.objects
    self.services = table.clone(game.services)
    for _, obj in game.objects do self.before[obj] = table.clone(obj) end
    return mark
end
function history:restore()
    game.services = self.services
    while #game.objects > self.count do table.remove(game.objects) end
    for obj, properties in self.before do
        table.clear(obj)
        for key, value in properties do rawset(obj, key, value) end
    end
end
function history:FinishRecording(mark, mode)
    assert(mark == self.open)
    self.open = nil
    if mode == 'Cancel' then self:restore(); return end
    self.commits += 1
    self.last = mark
end
function history:GetCanUndo() return self.last ~= nil, self.last end
function history:GetCanRedo() return self.redo ~= nil, self.redo end
function history:Undo() self:restore(); self.redo, self.last = self.last, nil end
local tests = {EditModeActive=true, players={}}
game.services.StudioTestService = tests
function tests:ExecuteMultiplayerTestAsync(count, token)
    assert(self.EditModeActive)
    self.EditModeActive, self.token, self.players = false, token, table.create(count, true)
end
function tests:GetTestArgs() return self.token end
function game:GetPlayers() return tests.players end
game.services.Players = game
local task = {spawn=function(fn) fn() end}
local workspace = game:GetService('Workspace')
local function add(class, name)
    local obj = Instance.new(class)
    obj.Name, obj.Parent = name, workspace
    return obj
end
local part, other = add('Part', 'Ramp'), add('Part', 'Ramp2')
local props = add('Folder', 'Props')
other.Transparency = .4
selection:Set({part,other})
local function execute(q)
-- OPERATIONS
end
local function edit(q)
    q.mark, q.selection = 'voice', execute({act='preview',folder=q.folder}):sub(4)
    return execute(q)
end
-- ASSERTIONS
local old = execute({act='preview'}):sub(4)
selection:Set({part})
assert(execute({act='property', selection=old, key='Transparency', value=.6}) == 'TP:moved')
assert(execute({act='inspect'}):find('Transparency 0.8',1,true))
-- Values: of one, of several that differ, of a model through its parts, and of one by its name. Nothing is recorded.
local function values(...) return execute({act='values', keys=table.concat({...}, ',')}) end
local function has(text, piece) assert(text:find(piece, 1, true), text) end
has(values('Size', 'Color'), '"value":"4,1,2"')
has(values('Size', 'Color'), '"value":"Dark grey#808080"')
selection:Set({part,other})
has(values('Transparency'), '"value":"0.8"')
has(values('Transparency'), '"value":"0.4"')
local gate = add('Model', 'Gate')
part.Parent, other.Parent, part.Anchored = gate, gate, true
selection:Set({gate})
has(values('Size'), '"value":"20,12.25,8"')
has(values('Anchored'), '"total":2')
has(execute({act='values', keys='Anchored', name='ramp two'}), 'TP:none')
has(execute({act='values', keys='Anchored', name='ramp 2'}), '"value":"false"')
selection:Set({props})
assert(values('Transparency') == 'TP:property')
selection:Set({})
assert(values('Size') == 'TP:missing')
part.Parent, other.Parent, part.Anchored = workspace, workspace, false
assert(history.commits == 0)
selection:Set({part,props})
assert(edit({act='property',key='Material',value='Neon'}) == 'TP:invalid')
assert(edit({act='move',folder='Props'}) == 'TP:invalid')
selection:Set({part,other})
assert(edit({act='property',key='Parent',value=false}) == 'TP:invalid')
assert(edit({act='property',key='CanQuery',value=false}) == 'TP:collision')
assert(history.commits == 0 and part.Material == Enum.Material.Plastic)
assert(edit({act='property',properties={Transparency='half', Material='Neon', CanCollide=false, CanQuery=false}}) == 'TP:OK')
assert(history.commits == 1 and part.Transparency == .4 and other.Transparency == .2)
for _, obj in selection:Get() do assert(obj.Material == Enum.Material.Neon and not obj.CanQuery and not obj.CanCollide) end
assert(execute({act='undo',mark='voice'}) == 'TP:OK')
assert(part.Transparency == .8 and other.Transparency == .4 and part.CanCollide and other.Material == Enum.Material.Plastic)
local saved = execute({act='preview',folder='Props'}):sub(4)
props.Name = 'Old Props'
local replacement = add('Folder','Props')
assert(execute({act='move',selection=saved,folder='Props',mark='wrong'}) == 'TP:moved')
assert(part.Parent == workspace and other.Parent == workspace)
replacement.Name, props.Name = 'Other', 'Props'
assert(edit({act='move',folder='Props'}) == 'TP:OK' and part.Parent == props and other.Parent == props)
assert(execute({act='where',name='Ramp'}) == 'TP:path:Workspace.Props.Ramp')
assert(execute({act='undo',mark='voice'}) == 'TP:OK' and part.Parent == workspace and other.Parent == workspace)
add('Folder','Pro_ps')
assert(edit({act='move',folder='Props'}) == 'TP:many' and other.Parent == workspace)
-- Ignore one of the two assignments, as if Studio refused the write. Cancel must restore both.
other.Massless = nil
setmetatable(other,{__newindex=function() end})
assert(edit({act='property',key='Massless',value=true}) == 'TP:failed')
assert(not part.Massless and history.commits == 2)
print('Selection, readback, undo and rollback passed')
