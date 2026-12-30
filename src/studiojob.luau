-- Never run a script to inspect it. Search references here; return locations, not a place dump.
local run = game:GetService("RunService")
local function localCopy() return game.GameId == 0 and game.PlaceId == 0 end
if q.act == "observe" then
    if not run:IsRunning() or not run:IsServer() or not localCopy() then return "TP:moved" end
    -- Only claim a transition actually observed on the server. Most projects
    -- have their own state names, and long rounds can outlast this sample.
    local active, ended = false, false
    if q.watchRound then
        for i=0,25 do
            local phase=workspace:GetAttribute("RoundState")
            if phase=="Active" then active=true end
            if active and phase=="Ended" then ended=true end
            if i<25 then task.wait(.1) end
        end
    else
        task.wait(2.5)
    end
    if q.token and (game:GetService("StudioTestService"):GetTestArgs() ~= q.token or #game:GetService("Players"):GetPlayers() ~= 2) then return "TP:moved" end
    local logs = game:GetService("LogService"):GetLogHistory()
    if #logs >= 512 or not run:IsRunning() then return "TP:full" end
    print(q.mark)
    for _,record in logs do
        if record.messageType == Enum.MessageType.MessageError or record.messageType == Enum.MessageType.MessageWarning then return "TP:red" end
    end
    return if ended then "TP:round" else "TP:clear"
end
if run:IsRunning() then return "TP:moved" end
if q.act == "isolated" then return if localCopy() then "TP:OK" else "TP:local" end
local editor = game:GetService("ScriptEditorService")
local function reply(rows)
    return "TP:"..game:GetService("HttpService"):JSONEncode({rows=rows})
end
local function clean(s) return string.lower(s):gsub("[%s_%-]", "") end
local function matches(o)
    -- A broad folder such as Rounds can hold hundreds of unrelated modules.
    local raw = if q.kind=="button" then o.Parent.Name else o.Name
    local name = clean(raw)
    local words = string.lower(raw:gsub("(%l)(%u)", "%1 %2"))
    local tags = o:GetTags()
    for _,term in q.terms do
        if name==term or words:find("%f[%w]"..term.."%f[%W]") then return true end
        for _,tag in tags do if clean(tag)==term then return true end end
    end
    return false
end
local function eligible(o)
    if q.kind == "button" then
        if not o:IsA("LocalScript") or not o.Enabled or not o:IsDescendantOf(game:GetService("StarterGui")) then return false end
        if not o.Parent:IsA("GuiButton") or not o.Parent.Active or not o.Parent.Visible then return false end
    elseif q.kind=="currency" then
        return o:IsA("ModuleScript") and matches(o)
    elseif not o:IsDescendantOf(game:GetService("ServerScriptService")) and not o:IsDescendantOf(workspace) then
        return false
    elseif not o:IsA("ModuleScript") and not (o:IsA("Script") and o.Enabled and (o.RunContext == Enum.RunContext.Server or o.RunContext == Enum.RunContext.Legacy)) then
        return false
    end
    local up=o.Parent
    while up and up~=game do
        if up:FindFirstChildOfClass("PackageLink") or clean(up.Name)=="packages" then return false end
        up=up.Parent
    end
    return matches(o)
end
-- Only place services. Never inspect Studio internals or CoreGui scripts.
local function project()
    local i, root, children, j = 0, nil, {}, 0
    return function()
        while j == #children do
            i+=1
            if not q.services[i] then return nil end
            root=game:FindFirstChildOfClass(q.services[i])
            children=if root then root:GetDescendants() else {}
            j=0
        end
        j+=1
        return children[j]
    end
end
if q.act == "uses" then
    local hits={}
    local bytes=0
    for o in project() do
        if o:IsA("LuaSourceContainer") then
            local ok,source=pcall(editor.GetEditorSource,editor,o)
            if not ok or not source then return "TP:partial" end
            bytes+=#source
            if bytes>16000000 then return "TP:partial" end
            if string.lower(source):find(q.term,1,true) then
                local line=0
                for text in (source.."\n"):gmatch("([^\n]*)\n") do
                    line+=1
                    if string.lower(text):find(q.term,1,true) then
                        local role="reference"
                        if text:find("FireServer") or text:find("FireClient") or text:find("FireAllClients") then role="send"
                        elseif text:find("OnClientEvent") or text:find("OnServerEvent") then role="receive"
                        elseif text:find("Tag") or text:find("GetInstanceAddedSignal") then role="tag" end
                        local alias=text:match("^%s*local%s+([%w_]+)%s*=")
                        if alias and q.remote then
                            if source:find("%f[%w_]"..alias.."%s*:%s*Fire") then role="send"
                            elseif source:find("%f[%w_]"..alias.."%s*%.%s*On%a+Event") then role="receive" end
                        end
                        table.insert(hits,{name=o:GetFullName(),line=line,role=role})
                        if #hits>100 then return "TP:partial" end
                    end
                end
            end
        elseif q.remote and (o:IsA("RemoteEvent") or o:IsA("RemoteFunction")) and string.lower(o.Name)==q.term then
            table.insert(hits,{name=o:GetFullName(),role="remote"})
        elseif not q.remote and (o:IsA("TextLabel") or o:IsA("TextButton")) and string.lower(o.Text):find(q.term,1,true) then
            table.insert(hits,{name=o:GetFullName(),role="text"})
        end
    end
    return reply(hits)
end
local rows={}
local found
if q.kind~="currency" and q.kind~="round" and not localCopy() then return "TP:local" end
for o in project() do
    if not o:IsA("LuaSourceContainer") then continue end
    if q.name and o:GetFullName()==q.name then
        if found or o:GetDebugId(32)~=q.id or not eligible(o) then return "TP:moved" end
        found=o
    elseif not q.name and eligible(o) then
        if #rows>=8 then return "TP:many" end
        local source=editor:GetEditorSource(o)
        if #source>32000 then return "TP:long" end
        local button=o.Parent:IsA("GuiButton") and o.Parent
        table.insert(rows,{name=o:GetFullName(),id=o:GetDebugId(32),source=source,class=o.ClassName,
            button=if button and button.Active and button.Visible then button.Name else nil})
    end
end
if q.act=="locate" then return reply(rows) end
if not found or editor:GetEditorSource(found)~=q.source then return "TP:moved" end
if q.act=="verify" then return if localCopy() then "TP:OK" else "TP:local" end
if q.act~="change" then return "TP:invalid" end
local history=game:GetService("ChangeHistoryService")
local recording=history:TryBeginRecording(q.mark)
if not recording then return "TP:busy" end
local applied=false
local ok=pcall(function()
    editor:UpdateSourceAsync(found,function(current)
        applied=current==q.source and found:GetFullName()==q.name and eligible(found) and not run:IsRunning() and localCopy()
        return if applied then q.replacement else nil
    end)
    applied=applied and editor:GetEditorSource(found)==q.replacement and found:GetFullName()==q.name
end)
local commit=ok and applied
history:FinishRecording(recording,if commit then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
local possible,mark=history:GetCanUndo()
if not commit then return "TP:failed" end
return if possible and mark==q.mark then "TP:OK" else "TP:history"
