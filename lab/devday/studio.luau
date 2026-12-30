-- One open place, for Studio's own tools (studio.py): instances with parents and properties, selection, undo and the script editor, enough for scripts that edit a place. Run with lune.
-- One JSON order a line on stdin, one JSON answer a line on stdout. It knows Roblox's names and nothing of TerpPilot.
local serde, stdio, luau, roblox = require("@lune/serde"), require("@lune/stdio"), require("@lune/luau"), require("@lune/roblox")
local V3, CF, C3 = roblox.Vector3, roblox.CFrame, roblox.Color3

local UP = {Part = "BasePart", SpawnLocation = "BasePart", WedgePart = "BasePart", MeshPart = "BasePart", BasePart = "PVInstance", Model = "PVInstance", Workspace = "Model", PVInstance = "Instance", Script = "BaseScript", LocalScript = "BaseScript", BaseScript = "LuaSourceContainer", ModuleScript = "LuaSourceContainer",
	LuaSourceContainer = "Instance", PointLight = "Light", SpotLight = "Light", Light = "Instance", ScreenGui = "LayerCollector", LayerCollector = "GuiBase2d", TextLabel = "GuiObject", TextButton = "GuiObject", Frame = "GuiObject", GuiObject = "GuiBase2d", GuiBase2d = "Instance", IntValue = "ValueBase", NumberValue = "ValueBase", StringValue = "ValueBase", BoolValue = "ValueBase", ValueBase = "Instance"}
local PART = {Position = V3.new(0, 0.5, 0), Size = V3.new(4, 1, 2), Anchored = false, CanCollide = true, Transparency = 0, Color = C3.fromRGB(163, 162, 165), Material = "Plastic", Reflectance = 0, CastShadow = true}
local HAS = {Script = {Source = 'print("Hello world!")\n', Disabled = false}, LocalScript = {Source = 'print("Hello world!")\n', Disabled = false}, ModuleScript = {Source = "local module = {}\n\nreturn module\n"}, Light = {Brightness = 1, Range = 8, Enabled = true, Color = C3.new(1, 1, 1)}, ValueBase = {Value = 0}, SpawnLocation = {Duration = 10, Neutral = true, Enabled = true}, GuiObject = {Text = "Label", Visible = true}}
local SERVICES = {"Workspace", "Players", "Lighting", "ReplicatedStorage", "ServerScriptService", "ServerStorage", "StarterGui", "StarterPack", "StarterPlayer", "SoundService", "Selection", "ChangeHistoryService", "ScriptEditorService", "HttpService", "RunService", "TweenService", "CollectionService"}

local count, game = 0, nil
local I = {}
local data = setmetatable({}, {__mode = "k"})
local methods, special = {}, {}

local function new(class)
	count += 1
	local o = setmetatable({}, I)
	local d = {class = class, id = "0_" .. count, kids = {}, props = {Name = class}, attrs = {}, tags = {}, locked = false}
	local at = class
	while at do
		for k, v in if at == "BasePart" then PART else HAS[at] or {} do if d.props[k] == nil then d.props[k] = v end end
		at = UP[at]
	end
	data[o] = d
	return o
end

local function event() return {Connect = function() return {Disconnect = function() end, Connected = true} end, Once = function() return {Disconnect = function() end} end, Wait = function() end} end

local function detach(o)
	local d = data[o]
	if d.parent then local kids = data[d.parent].kids; local i = table.find(kids, o); if i then table.remove(kids, i) end end
	d.parent = nil
end
local function attach(o, p) detach(o); if p then data[o].parent = p; table.insert(data[p].kids, o) end end

I.__tostring = function(o) return data[o].props.Name end
I.__index = function(o, k)
	local d = data[o]
	if k == "Parent" then return d.parent elseif k == "ClassName" then return d.class end
	if k == "CFrame" and d.props.Position then return (d.props.Turn or CF.new()) + d.props.Position end
	if k == "Orientation" and d.props.Position then return d.props.Orientation or V3.new() end
	if special[d.class] and special[d.class][k] ~= nil then return special[d.class][k] end
	if methods[k] then return methods[k] end
	if d.props[k] ~= nil then return d.props[k] end
	if k == "PrimaryPart" or k == "CurrentCamera" then return nil end
	for _, c in d.kids do if data[c].props.Name == k then return c end end
	if k == "Changed" or k:match("ed$") or k:match("ing$") then return event() end
	error(k .. " is not a valid member of " .. d.class .. ' "' .. o:GetFullName() .. '"', 2)
end
I.__newindex = function(o, k, v)
	local d = data[o]
	if k == "Parent" then attach(o, v)
	elseif k == "CFrame" then d.props.Position = v.Position; d.props.Turn = v - v.Position
	else
		if d.props[k] ~= nil and typeof(d.props[k]) ~= typeof(v) and not (k == "Material" or k == "Value") then error("Unable to assign property " .. k .. ". " .. typeof(d.props[k]) .. " expected, got " .. typeof(v), 2) end
		if d.props[k] == nil and UP[d.class] == "BasePart" and not ({TopSurface = 1, BottomSurface = 1, BrickColor = 1, Shape = 1, Orientation = 1, Massless = 1, CollisionGroup = 1, CanTouch = 1, CanQuery = 1, Locked = 1})[k] then error(k .. " is not a valid member of " .. d.class, 2) end
		d.props[k] = v
	end
end

function methods.IsA(o, class) local at = data[o].class; while at do if at == class then return true end; at = UP[at] end; return class == "Instance" end
function methods.GetChildren(o) return table.clone(data[o].kids) end
function methods.GetDescendants(o) local out = {}; local function go(x) for _, c in data[x].kids do table.insert(out, c); go(c) end end; go(o); return out end
function methods.FindFirstChild(o, name, deep) for _, c in data[o].kids do if data[c].props.Name == name then return c end end; if deep then for _, c in o:GetDescendants() do if data[c].props.Name == name then return c end end end; return nil end
function methods.WaitForChild(o, name) return o:FindFirstChild(name) or error("Infinite yield possible on " .. name) end
function methods.FindFirstChildOfClass(o, class) for _, c in data[o].kids do if data[c].class == class then return c end end; return nil end
function methods.FindFirstChildWhichIsA(o, class) for _, c in data[o].kids do if c:IsA(class) then return c end end; return nil end
function methods.FindFirstAncestorOfClass(o, class) local p = data[o].parent; while p do if data[p].class == class then return p end; p = data[p].parent end; return nil end
function methods.IsDescendantOf(o, top) local p = data[o].parent; while p do if p == top then return true end; p = data[p].parent end; return false end
function methods.IsAncestorOf(o, x) return x:IsDescendantOf(o) end
function methods.GetFullName(o) local out, p = data[o].props.Name, data[o].parent; while p and p ~= game do out = data[p].props.Name .. "." .. out; p = data[p].parent end; return out end
function methods.GetDebugId(o) return data[o].id end
function methods.SetAttribute(o, k, v) data[o].attrs[k] = v end
function methods.GetAttribute(o, k) return data[o].attrs[k] end
function methods.GetAttributes(o) return table.clone(data[o].attrs) end
function methods.AddTag(o, t) data[o].tags[t] = true end
function methods.HasTag(o, t) return data[o].tags[t] == true end
function methods.RemoveTag(o, t) data[o].tags[t] = nil end
function methods.GetPropertyChangedSignal() return event() end
function methods.Destroy(o) for _, c in table.clone(data[o].kids) do c:Destroy() end; detach(o) end
methods.Remove = methods.Destroy
function methods.ClearAllChildren(o) for _, c in table.clone(data[o].kids) do c:Destroy() end end
function methods.Clone(o) local x = new(data[o].class); data[x].props = table.clone(data[o].props); data[x].attrs = table.clone(data[o].attrs); for _, c in data[o].kids do c:Clone().Parent = x end; return x end
function methods.GetService(_, name) for _, c in data[game].kids do if data[c].class == name then return c end end; error("'" .. name .. "' is not a valid Service name") end
function methods.PivotTo(o, cf) o.CFrame = cf end
function methods.GetPivot(o) return if data[o].props.Position then o.CFrame else CF.new() end
function methods.GetBoundingBox(o)
	local low, high
	for _, p in o:GetDescendants() do if p:IsA("BasePart") then local a, b = p.Position - p.Size / 2, p.Position + p.Size / 2; low = if low then V3.new(math.min(low.X, a.X), math.min(low.Y, a.Y), math.min(low.Z, a.Z)) else a; high = if high then V3.new(math.max(high.X, b.X), math.max(high.Y, b.Y), math.max(high.Z, b.Z)) else b end end
	low, high = low or V3.new(), high or V3.new(); return CF.new((low + high) / 2), high - low
end

-- ---- what Studio keeps for itself
local chosen, past, ahead, recording, opened, view = {}, {}, {}, nil, nil, nil
local function picture()
	local out = {}
	local function go(o) local d = data[o]; table.insert(out, {o = o, parent = d.parent, props = table.clone(d.props), attrs = table.clone(d.attrs), kids = table.clone(d.kids)}); for _, c in d.kids do go(c) end end
	go(game); return out
end
local function put(p) for o in data do data[o].parent = nil; data[o].kids = {} end; for _, r in p do data[r.o].parent = r.parent; data[r.o].props = table.clone(r.props); data[r.o].attrs = table.clone(r.attrs); data[r.o].kids = table.clone(r.kids) end end
local function step(name, before) table.insert(past, {name = name, before = before, after = picture()}); table.clear(ahead) end

special.Selection = {Get = function() local out = {}; for _, o in chosen do if o:IsDescendantOf(game) then table.insert(out, o) end end; return out end, Set = function(_, list) chosen = table.clone(list) end, Add = function(_, list) for _, o in list do table.insert(chosen, o) end end, SelectionChanged = event()}
special.ChangeHistoryService = {
	TryBeginRecording = function(_, name) if recording then return nil end; recording = {name = name, before = picture()}; return name end,
	FinishRecording = function(_, _, how) local r = recording; recording = nil; if r then if how == "Cancel" then put(r.before) else step(r.name, r.before) end end end,
	IsRecordingInProgress = function() return recording ~= nil end,
	SetWaypoint = function(_, name) step(name, if #past > 0 then past[#past].after else picture()) end,
	GetCanUndo = function() return #past > 0, if #past > 0 then past[#past].name else nil end, GetCanRedo = function() return #ahead > 0, if #ahead > 0 then ahead[#ahead].name else nil end,
	Undo = function() local s = table.remove(past); if s then put(s.before); table.insert(ahead, s) end end, Redo = function() local s = table.remove(ahead); if s then put(s.after); table.insert(past, s) end end, ResetWaypoints = function() past, ahead = {}, {} end}
special.ScriptEditorService = {
	GetEditorSource = function(_, o) return data[o].props.Source end, UpdateSourceAsync = function(_, o, f) local was = picture(); local s = f(data[o].props.Source); if s then data[o].props.Source = s; step("Edit script", was) end end,
	OpenScriptDocumentAsync = function(_, o, how) opened = {o = o, line = if how and how.HighlightRange then how.HighlightRange.Start.Line else 1}; return true end,
	FindScriptDocument = function(_, o) return if opened and opened.o == o then {GetSelection = function() return opened.line end, GetScript = function() return o end, GetLine = function(_, n) return string.split(data[o].props.Source, "\n")[n] end} else nil end, GetScriptDocuments = function() return {} end}
special.HttpService = {JSONDecode = function(_, s) return serde.decode("json", s) end, JSONEncode = function(_, v) return serde.encode("json", v) end, GenerateGUID = function() count += 1; return "{" .. count .. "}" end}
special.RunService = {IsEdit = function() return true end, IsStudio = function() return true end, IsRunning = function() return false end, IsServer = function() return true end, IsClient = function() return false end, Heartbeat = event()}
special.Camera = {ZoomToExtents = function(_, cf) view = cf end, WorldToViewportPoint = function() return V3.new(1, 1, 1), true end}

local Enum = setmetatable({}, {__index = function(_, kind) return setmetatable({}, {__index = function(_, name) return if kind == "FinishRecordingOperation" then name else name end}) end})

local function begin(place)
	game = new("DataModel"); data[game].props.Name = place.title; data[game].props.PlaceId = 0; data[game].props.GameId = 0
	for _, name in SERVICES do new(name).Parent = game end
	local ws = game:GetService("Workspace"); data[ws].props.Gravity = 196.2; local cam = new("Camera"); cam.Parent = ws; data[ws].props.CurrentCamera = cam
	new("StarterPlayerScripts").Parent = game:GetService("StarterPlayer"); new("StarterCharacterScripts").Parent = game:GetService("StarterPlayer")
	for _, r in place.instances do
		local o = new(r.ClassName); o.Name = r.Name
		for k, v in r do
			if k == "Position" or k == "Size" then o[k] = V3.new(v[1], v[2], v[3]) elseif k == "Color" then o[k] = C3.fromRGB(v[1], v[2], v[3]) elseif k ~= "ClassName" and k ~= "Name" and k ~= "parent" then o[k] = v end
		end
		local p = game; for _, name in string.split(r.parent, "/") do p = p:FindFirstChild(name) or p end; o.Parent = p
	end
end

local function plain(v)
	local t = typeof(v)
	if t == "Vector3" then return {math.round(v.X * 1e4) / 1e4, math.round(v.Y * 1e4) / 1e4, math.round(v.Z * 1e4) / 1e4} elseif t == "Color3" then return {math.round(v.R * 255), math.round(v.G * 255), math.round(v.B * 255)}
	elseif t == "number" then return math.round(v * 1e4) / 1e4 elseif t == "string" or t == "boolean" then return v end
	return nil
end
local function state()
	local parts, picked = {}, {}
	for _, o in game:GetDescendants() do
		local d = data[o]
		if d.parent ~= game and d.class ~= "Camera" and not d.class:match("^Starter.*Scripts$") then
			local r = {ClassName = d.class, parent = data[d.parent].props.Name}; for k, v in d.props do if k ~= "Name" and k ~= "Turn" then r[k] = plain(v) end end
			local name, n = d.props.Name, 1; while parts[name] do n += 1; name = d.props.Name .. " " .. n end; parts[name] = r
		end
	end
	for _, o in special.Selection.Get() do table.insert(picked, data[o].props.Name) end
	return {parts = parts, selected = picked, open = if opened then data[opened.o].props.Name else "", undo = #past}
end

local acts = {}
function acts.begin(q) begin(q.place); past, ahead, chosen, opened, recording = {}, {}, {}, nil, nil; return "" end
function acts.state() return serde.encode("json", state()) end
function acts.luau(q)
	local said = {}
	local Instances = {new = function(class, parent) local o = new(class); if parent then o.Parent = parent end; return o end}
	local env = {game = game, workspace = game:GetService("Workspace"), Instance = Instances, Enum = Enum, Vector3 = V3, CFrame = CF, Color3 = C3, Vector2 = roblox.Vector2, UDim2 = roblox.UDim2, UDim = roblox.UDim, BrickColor = roblox.BrickColor, print = function(...) local o = {}; for _, v in {...} do table.insert(o, tostring(v)) end; table.insert(said, table.concat(o, " ")) end,
		warn = function(...) table.insert(said, tostring((...))) end, typeof = function(v) return if type(v) == "table" and data[v] then "Instance" else typeof(v) end, task = {wait = function() return 0 end, spawn = function(f, ...) f(...) end, defer = function(f, ...) f(...) end, delay = function() end}, wait = function() return 0 end, tick = os.clock, require = function(m) return luau.load(data[m].props.Source, {debugName = data[m].props.Name})() end}
	local f = luau.load(q.code, {debugName = "command", environment = env, injectGlobals = true})
	local ok, got = pcall(f)
	if not ok then error(tostring(got), 0) end
	return if got ~= nil then tostring(got) else table.concat(said, "\n")
end
function acts.hand(q)
	local was = picture(); local function one(name) local o = game:FindFirstChild(name, true); return o or error("there is no " .. tostring(name), 0) end
	if q.act == "select" then special.Selection:Set({one(q.part)}); return "" end
	if q.act == "add" then local o = new(q.kind); o.Name = q.name or q.kind; if data[o].props.Position then o.Anchored = true end; o.Parent = one(q.parent or "Workspace"); special.Selection:Set({o})
	elseif q.act == "rename" then one(q.part).Name = q.to elseif q.act == "remove" then one(q.part):Destroy()
	elseif q.act == "source" then local o = one(q.script); local s = data[o].props.Source; local i, j = string.find(s, q.old, 1, true); if not i then error("that is not in the script", 0) end; data[o].props.Source = string.sub(s, 1, i - 1) .. q.new .. string.sub(s, j + 1)
	elseif q.act == "undo" then special.ChangeHistoryService.Undo(); return ""
	elseif q.act == "set" then local o, v = one(q.part), q.to; local now = data[o].props[q.property]
		if type(v) == "table" then v = if q.property == "Color" then C3.fromRGB(v[1], v[2], v[3]) else V3.new(v[1], v[2], v[3]) end
		if now == nil and q.property ~= "Orientation" then error("it has no " .. q.property, 0) end; o[q.property] = v
	else error("nobody can " .. tostring(q.act), 0) end
	step("by hand", was); return ""
end

while true do
	local ok, line = pcall(stdio.readLine)
	if not ok or not line or line == "" then break end
	local q = serde.decode("json", line)
	local fine, got = pcall(acts[q.do_], q)
	stdio.write(serde.encode("json", {ok = fine, text = tostring(got)}) .. "\n")
end
