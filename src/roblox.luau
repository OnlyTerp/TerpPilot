-- q is JSON decoded by the client prefix. Only watch runs in the Play server.
local act = q.act
local function namedScript()
    local found
    for _, object in game:GetDescendants() do
        if object:IsA("LuaSourceContainer") and object:GetFullName() == q.name then
            if found then return nil, "TP:many" end
            found = object
        end
    end
    if not found then return nil, "TP:none" end
    return found
end

local function serverScript(object)
    return object:IsA("Script") and object.Enabled
        and (object.RunContext == Enum.RunContext.Server or object.RunContext == Enum.RunContext.Legacy)
        and (object:IsDescendantOf(workspace) or object:IsDescendantOf(game:GetService("ServerScriptService")))
end

if act == "watch" then
    local run = game:GetService("RunService")
    if not run:IsServer() or not run:IsRunning() then return "TP:moved" end
    local found, problem = namedScript()
    if not found then return problem end
    if not serverScript(found) or found.Source ~= q.source then return "TP:moved" end
    task.wait(if q.waited then 6 else 2.5)
    if not run:IsRunning() or not serverScript(found) or found.Source ~= q.source then return "TP:moved" end
    local records = game:GetService("LogService"):GetLogHistory()
    if #records >= 512 then return "TP:full" end
    print(q.mark)
    for _, record in records do
        if record.messageType == Enum.MessageType.MessageError then return "TP:red" end
        if record.messageType == Enum.MessageType.MessageWarning and record.message:find("Infinite yield") then return "TP:waiting" end
    end
    return "TP:clear"
end
local selection = game:GetService("Selection")
local history = game:GetService("ChangeHistoryService")
local selected = selection:Get()

if act == "source" or act == "repair" then
    local found, problem = namedScript()
    if not found then return problem end
    if not serverScript(found) then return "TP:server" end
    local editor = game:GetService("ScriptEditorService")
    local source = editor:GetEditorSource(found)
    if #source > 32000 then return "TP:long" end
    local id = found:GetDebugId(32)
    if act == "source" then
        local result = {id = id, source = source}
        if q.children then
            local names = {}
            for _, object in workspace:GetChildren() do
                if #names >= 512 or #object.Name > 128 then
                    names = nil
                    break
                end
                table.insert(names, object.Name)
            end
            result.children = names
        end
        return "TP:" .. game:GetService("HttpService"):JSONEncode(result)
    end
    if id ~= q.id or source ~= q.source or game:GetService("RunService"):IsRunning() then return "TP:moved" end
    if q.child then
        local matches = 0
        for _, object in workspace:GetChildren() do
            if object.Name == q.absent then return "TP:moved" end
            if object.Name == q.child then matches += 1 end
        end
        if matches ~= 1 then return "TP:invalid" end
    end
    local recording = history:TryBeginRecording(q.mark)
    if not recording then return "TP:busy" end
    -- Catch editor failures only to close the recording. Never run the script here.
    local changed = false
    local ok = pcall(function()
        editor:UpdateSourceAsync(found, function(current)
            changed = current == source and found:GetFullName() == q.name and serverScript(found)
            return if changed then q.replacement else nil
        end)
        changed = changed and editor:GetEditorSource(found) == q.replacement
    end)
    local commit = ok and changed
    history:FinishRecording(recording, if commit then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
    local possible, mark = history:GetCanUndo()
    return if commit and possible and mark == q.mark then "TP:OK" else "TP:failed"
end

local function spoken(text)
    return string.lower(text):gsub("[%s_%-]", "")
end

-- Bind the destination as well as the selection across the approval.
local folder
if q.folder then
    local needle = spoken(q.folder)
    for _, object in game:GetDescendants() do
        if object:IsA("Folder") and spoken(object.Name) == needle then
            if folder then return "TP:many" end
            folder = object
        end
    end
    if not folder then return "TP:none" end
end

if act == "buffer" or act == "patch" then
    local script = game:GetService("StudioService").ActiveScript
    local doc = script and game:GetService("ScriptEditorService"):FindScriptDocument(script)
    if not doc or not script:IsDescendantOf(game) then return "TP:editor" end
    local text = doc:GetText()
    if #text > 48000 then return "TP:invalid" end
    local line = doc:GetSelection()
    local name, id, mark = script:GetFullName(), doc:GetDebugId(32), doc:GetSelectedText()
    if act == "buffer" then
        return "TP:" .. game:GetService("HttpService"):JSONEncode({
            file = name, document = id, text = text, line = line, selection = mark,
        })
    end
    local before = q.before
    if id ~= before.document or name ~= before.file or text ~= before.text
        or line ~= before.line or mark ~= before.selection then return "TP:moved" end
    local first, last = text:find(q.old, 1, true)
    if not first or text:find(q.old, first + 1, true) then return "TP:invalid" end
    -- ScriptDocument uses one-based UTF-8 byte columns and an exclusive end.
    local function position(offset)
        local prefix = text:sub(1, offset - 1)
        local _, lines = prefix:gsub("\n", "")
        return lines + 1, offset - (prefix:match("^.*()\n") or 0)
    end
    local row, col = position(first)
    local endRow, endCol = position(last + 1)
    if not doc:EditTextAsync(q.new, row, col, endRow, endCol) then return "TP:moved" end
    return "TP:OK"
end

local function spoken(text)
    return string.lower(text):gsub("[%s_%-]", "")
end

local function signature()
    local ids = {}
    for _, object in selected do
        table.insert(ids, object:GetDebugId(32))
    end
    table.sort(ids)
    return "selection:" .. table.concat(ids, ",") .. (if folder then "|" .. folder:GetDebugId(32) else "")
end

local function openScript(object)
    local editor = game:GetService("ScriptEditorService")
    local line = q.line or 1
    local ok = editor:OpenScriptDocumentAsync(object, {
        HighlightRange = {Start = {Line = line, Character = 1}, End = {Line = line, Character = 2}},
    })
    local doc = ok and editor:FindScriptDocument(object)
    if not doc or doc:GetSelection() ~= line then
        return "TP:editor"
    end
    return "TP:OK"
end

-- A reported error must match the whole path, including case. Spoken names
-- may split camel case or omit punctuation; two matches are never a choice.
local function search()
    local needle = spoken(q.name)
    local found
    if act == "error" or act == "excerpt" then
        local problem
        found, problem = namedScript()
        if not found then return problem end
    else
        for _, object in game:GetDescendants() do
            if act ~= "find" and act ~= "where" and not object:IsA("LuaSourceContainer") then continue end
            if spoken(object.Name) ~= needle then continue end
            if found then return "TP:many" end
            found = object
        end
    end
    if not found then return "TP:none" end
    if act == "where" then return "TP:path:" .. found:GetFullName() end
    if act == "excerpt" then
        local source = game:GetService("ScriptEditorService"):GetEditorSource(found)
        local number = 0
        for line in string.gmatch(source .. "\n", "([^\n]*)\n") do
            number += 1
            if number == q.line then
                return if #line <= 240 then "TP:line:" .. line else "TP:none"
            end
        end
        return "TP:none"
    end
    selection:Set({found})
    if selection:Get()[1] ~= found then return "TP:missing" end
    if act == "find" then return "TP:OK" end
    return openScript(found)
end

if act == "preview" then
    return "TP:" .. signature()
elseif act == "undo" then
    local possible, name = history:GetCanUndo()
    if not possible or (q.mark ~= "" and name ~= q.mark) then return "TP:moved" end
    history:Undo()
    local available, redo = history:GetCanRedo()
    if available and redo == name then return "TP:OK" end
    return "TP:failed"
elseif act == "find" or act == "where" or act == "script" or act == "error" or act == "excerpt" then
    return search()
elseif act == "multiplayer" then
    local tests = game:GetService("StudioTestService")
    if not tests.EditModeActive or game.GameId ~= 0 or game.PlaceId ~= 0 then return "TP:busy" end
    task.spawn(function()
        tests:ExecuteMultiplayerTestAsync(2, q.token)
    end)
    return "TP:started"
end

-- What he asked for, of the selection or of one named object. A model has no
-- colour of its own, so there its parts answer. It changes nothing.
if act == "values" then
    local asked = selected
    if q.name then
        asked = {}
        for _, object in game:GetDescendants() do
            if spoken(object.Name) == spoken(q.name) then table.insert(asked, object) end
        end
        if #asked > 1 then return "TP:many" end
    end
    if #asked == 0 then return if q.name then "TP:none" else "TP:missing" end
    local function own(object, key)
        if key == "Size" and object:IsA("Model") then return object:GetExtentsSize() end
        if key == "Position" and object:IsA("Model") then return object:GetPivot().Position end
        return object[key]
    end
    local rows = {}
    for _, key in q.keys:split(",") do
        local seen, total = {}, 0
        local function add(object)
            local ok, value = pcall(own, object, key)
            if not ok or value == nil then return false end
            if key == "Size" or key == "Position" or key == "Orientation" then
                value = ("%.4g,%.4g,%.4g"):format(value.X, value.Y, value.Z)
            elseif key == "Color" then
                value = object.BrickColor.Name .. "#" .. value:ToHex()
            elseif key == "Material" then
                value = value.Name
            end
            if type(value) == "number" then value = ("%.4g"):format(value) end
            total += 1
            value = tostring(value)
            seen[value] = (seen[value] or 0) + 1
            return true
        end
        for _, object in asked do
            if not add(object) then
                for _, child in object:GetDescendants() do
                    if child:IsA("BasePart") then add(child) end
                end
            end
        end
        if total == 0 then return "TP:property" end
        local values = {}
        for value, count in seen do table.insert(values, {value=value, count=count}) end
        table.sort(values, function(a, b) return a.count > b.count or a.count == b.count and a.value < b.value end)
        table.insert(rows, {key=key, total=total, values=values})
    end
    return "TP:values:" .. game:GetService("HttpService"):JSONEncode({
        count=#asked, name=asked[1].Name, class=asked[1].ClassName, rows=rows,
    })
end

local first = selected[1]
local switches = {Anchored=true, CanCollide=true, CanTouch=true, CanQuery=true, CastShadow=true, Massless=true}
if act == "inspect" then
    if #selected ~= 1 or not first:IsA("BasePart") then return "TP:invalid" end
    local values = {"Material " .. first.Material.Name, "Color #" .. first.Color:ToHex(),
        ("Transparency %.4g"):format(first.Transparency), ("Reflectance %.4g"):format(first.Reflectance)}
    for key in switches do table.insert(values, key .. " " .. tostring(first[key])) end
    return "TP:properties:" .. table.concat(values, ", ")
elseif act == "focus" then
    if #selected ~= 1 or not first:IsDescendantOf(workspace) then return "TP:missing" end
    local frame, size
    if first:IsA("Model") then
        frame, size = first:GetBoundingBox()
    elseif first:IsA("BasePart") then
        frame, size = first.CFrame, first.Size
    else
        return "TP:invalid"
    end
    local camera = workspace.CurrentCamera
    camera:ZoomToExtents(frame, size)
    local _, visible = camera:WorldToViewportPoint(frame.Position)
    return if visible then "TP:OK" else "TP:failed"
end

if q.selection ~= signature() then return "TP:moved" end
if act ~= "service" and (act ~= "insert" or q.selected) then
    if not first then return "TP:missing" end
    if (act == "rename" or act == "insert" or act == "spawn") and #selected ~= 1 then
        return "TP:invalid"
    end
end
local parent, updates = nil, {}
if act == "service" then
    if game:FindService(q.kind) then return "TP:exists" end
elseif act == "move" then
    parent = folder
    local changed = false
    for _, object in selected do
        if object.Parent == game or object == parent or parent:IsDescendantOf(object) then return "TP:invalid" end
        if object.Parent ~= parent then changed = true end
    end
    if not changed then return "TP:unchanged" end
elseif act == "insert" then
    if q.selected then
        parent = first
    elseif q.parent then
        parent = game:FindService(q.parent)
    elseif q.kind == "LocalScript" then
        parent = game:GetService("StarterPlayer"):FindFirstChildOfClass("StarterPlayerScripts")
    else
        parent = game:GetService("ServerScriptService")
    end
    if not parent then return "TP:missing" end
elseif act == "spawn" then
    if not first:IsA("BasePart") or not first:IsDescendantOf(workspace) then return "TP:invalid" end
elseif act == "group" then
    parent = first.Parent
    for _, object in selected do
        if object.Parent ~= parent or not object:IsDescendantOf(workspace) then return "TP:invalid" end
    end
elseif act == "rename" then
    if first.Parent == game then return "TP:invalid" end
    if first.Name == q.name then return "TP:unchanged" end
else
    for _, object in selected do
        if not object:IsA("BasePart") then return "TP:invalid" end
        if act == "scale" then
            local size = object.Size * q.value
            if math.min(size.X, size.Y, size.Z) < 0.001 or math.max(size.X, size.Y, size.Z) > 2048 then
                return "TP:invalid"
            end
            updates[object] = {Size=size}
        elseif act == "property" then
            local desired = q.properties or {[q.key]=q.value}
            local values = {}
            for key, raw in desired do
                local value = raw
                if key == "Transparency" and raw == "half" then
                    value = object.Transparency / 2
                elseif key == "Material" then
                    value = Enum.Material[raw]
                elseif key == "Color" then
                    value = Color3.fromHex(raw)
                elseif key == "Transparency" or key == "Reflectance" then
                    if type(raw) ~= "number" or raw < 0 or raw > 1 then return "TP:invalid" end
                elseif not switches[key] or type(raw) ~= "boolean" then
                    return "TP:invalid"
                end
                if value == nil then return "TP:invalid" end
                if object[key] ~= value then values[key] = value end
            end
            if desired.CanQuery == false and (desired.CanCollide == true or desired.CanCollide == nil and object.CanCollide) then
                return "TP:collision"
            end
            if next(values) then updates[object] = values end
        elseif act == "anchor" or act == "unanchor" then
            if object.Anchored ~= (act == "anchor") then updates[object] = {Anchored=act == "anchor"} end
        else
            return "TP:invalid"
        end
    end
    if not next(updates) then return "TP:unchanged" end
end

local recording = history:TryBeginRecording(q.mark)
if not recording then return "TP:busy" end
local created
local ok = pcall(function()
    if act == "service" then
        created = game:GetService(q.kind)
        assert(game:FindService(q.kind) == created and created.Parent == game)
    elseif act == "spawn" then
        created = Instance.new("SpawnLocation")
        created.Anchored = true
        created.CFrame = first.CFrame * CFrame.new(0, (first.Size.Y + created.Size.Y) / 2, 0)
        created.Parent = workspace
        assert(created.Parent == workspace and created.Anchored)
    elseif act == "insert" then
        created = Instance.new(q.kind)
        created.Name = q.name
        created.Parent = parent
        assert(created:IsA(q.kind) and created.Name == q.name and created.Parent == parent)
    elseif act == "group" or act == "move" then
        if act == "group" then
            created = Instance.new("Model")
            created.Name = q.name
            created.Parent = parent
            assert(created.Name == q.name and created.Parent == parent)
        end
        local destination = created or parent
        for _, object in selected do object.Parent = destination end
        for _, object in selected do assert(object.Parent == destination) end
    elseif act == "rename" then
        first.Name = q.name
        assert(first.Name == q.name)
    else
        for object, values in updates do
            -- CanQuery can be turned off only after collisions are off.
            if values.CanCollide == false then object.CanCollide = false end
            for key, value in values do
                if key ~= "CanCollide" or value then object[key] = value end
            end
        end
        for object, values in updates do
            for key, value in values do
                if key == "Transparency" or key == "Reflectance" then
                    assert(math.abs(object[key] - value) < 0.00001)
                else
                    assert(object[key] == value)
                end
            end
        end
    end
end)
history:FinishRecording(recording, if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
if not ok then return "TP:failed" end
local available, name = history:GetCanUndo()
if not available or name ~= q.mark then return "TP:history" end
if created then selection:Set({created}) end
return "TP:OK"
