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

local function signature()
    local ids = {}
    for _, object in selected do
        table.insert(ids, object:GetDebugId(32))
    end
    table.sort(ids)
    return "selection:" .. table.concat(ids, ",")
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

local function search()
    -- A reported error must match the whole path, including case. Spoken names
    -- may split camel case or omit punctuation; two matches are never a choice.
    local function spoken(text)
        return string.lower(text):gsub("[%s_%-]", "")
    end
    local needle = spoken(q.name)
    local found
    if act == "error" or act == "excerpt" then
        local problem
        found, problem = namedScript()
        if not found then return problem end
    else
        for _, object in game:GetDescendants() do
            if act ~= "find" and not object:IsA("LuaSourceContainer") then continue end
            if spoken(object.Name) ~= needle then continue end
            if found then return "TP:many" end
            found = object
        end
    end
    if not found then return "TP:none" end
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
elseif act == "find" or act == "script" or act == "error" or act == "excerpt" then
    return search()
end

local first = selected[1]
if act == "focus" then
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
if act ~= "insert" or q.selected then
    if not first then return "TP:missing" end
    if (act == "rename" or act == "insert" or act == "spawn") and #selected ~= 1 then
        return "TP:invalid"
    end
end
local parent, updates = nil, {}
if act == "insert" then
    if q.selected then
        parent = first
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
            updates[object] = size
        elseif act == "property" then
            if q.key ~= "CanCollide" and q.key ~= "Transparency" then return "TP:invalid" end
            if object[q.key] ~= q.value then updates[object] = q.value end
        elseif act == "anchor" or act == "unanchor" then
            if object.Anchored ~= (act == "anchor") then updates[object] = act == "anchor" end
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
    if act == "spawn" then
        created = Instance.new("SpawnLocation")
        created.Anchored = true
        created.CFrame = first.CFrame * CFrame.new(0, (first.Size.Y + created.Size.Y) / 2, 0)
        created.Parent = workspace
        assert(created.Parent == workspace and created.Anchored)
    elseif act == "insert" then
        created = Instance.new(q.kind)
        created.Name = q.name
        created.Parent = parent
        assert(created.Name == q.name and created.Parent == parent)
    elseif act == "group" then
        created = Instance.new("Model")
        created.Name = q.name
        created.Parent = parent
        for _, object in selected do
            object.Parent = created
            assert(object.Parent == created)
        end
    elseif act == "rename" then
        first.Name = q.name
        assert(first.Name == q.name)
    else
        local key = if act == "scale" then "Size" else q.key or "Anchored"
        for object, value in updates do
            object[key] = value
            if key == "Transparency" then
                assert(math.abs(object[key] - value) < 0.00001)
            else
                assert(object[key] == value)
            end
        end
    end
end)
history:FinishRecording(recording, if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
if not ok then return "TP:failed" end
if created then selection:Set({created}) end
return "TP:OK"
