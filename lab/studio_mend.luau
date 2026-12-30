-- Plays Studio for broken_place.py. q.tree is the place, q.texts are its scripts as they are now, q.done the edits that can be undone.
-- q.edit runs as Edit code. q.play begins a test: with q.start and q.live the check of studiolive.luau is polled as studioplace.py does it.
local http, out, printed = new('Configuration', 'HttpService'), {}, {}
services.HttpService = http
local function decoded(text)
    local at = 1
    local value
    local function skip() at = text:find('[^ \t\r\n]', at) or #text + 1 end
    local function word()
        local out = {}
        at += 1
        while true do
            local a, b = text:find('^[^"\\]+', at)
            if a then table.insert(out, text:sub(a, b)) at = b + 1 end
            local c = text:sub(at, at)
            if c == '"' then at += 1 return table.concat(out) end
            local e = text:sub(at + 1, at + 1)
            if e == 'u' then table.insert(out, utf8.char(tonumber(text:sub(at + 2, at + 5), 16))) at += 6
            else table.insert(out, ({n = '\n', r = '\r', t = '\t', b = '\b', f = '\f'})[e] or e) at += 2 end
        end
    end
    function value()
        skip()
        local c = text:sub(at, at)
        if c == '"' then return word() end
        if c == '{' or c == '[' then
            local out = {}
            at += 1
            skip()
            while not text:find('^[%]}]', at) do
                local key
                if c == '{' then key = word() skip() at += 1 end
                local v = value()
                if key then out[key] = v else table.insert(out, v) end
                skip()
                if text:sub(at, at) == ',' then at += 1 skip() end
            end
            at += 1
            return out
        end
        local a, b = text:find('^[%w%.%+%-]+', at)
        at = b + 1
        local s = text:sub(a, b)
        return if s == 'true' then true elseif s == 'false' then false elseif s == 'null' then nil else tonumber(s)
    end
    return value()
end
METHODS.Configuration = {JSONEncode = function(_, v) return json(v) end, JSONDecode = function(_, s) return decoded(s) end}
make(new('Terrain'), services.Workspace)
local extra = {q = {ops = q.tree, mark = 'x'}, print = function(...) table.insert(printed, table.concat({...}, ' ')) end}
local function call(code, name)
    local fn, why = chunk(code, name, extra)
    if not fn then error(why) end
    return fn()
end
assert(call(q.writer, 'put') == 'TP:built:x')
local byPath, code = {}, {}
for _, x in services.Workspace.Parent:GetDescendants() do
    if x:IsA('LuaSourceContainer') then
        local path = x:GetFullName()
        byPath[path] = x
        table.insert(code, path)
        local text = if q.guarded then q.guarded[path] else q.texts[path]
        if text then rawget(x, '_').props.Source = text end
    end
end
if q.edit then
    local done, undone, open = q.done, nil, nil
    services.Selection = new('Configuration', 'Selection')
    METHODS.Configuration.Get = function() return {} end
    METHODS.ScriptEditorService.UpdateSourceAsync = function(_, x, fn)
        assert(open, 'no recording')
        local text = fn(x.Source)
        if text then
            table.insert(open.was, {x:GetFullName(), x.Source})
            rawget(x, '_').props.Source = text
        end
    end
    METHODS.ChangeHistoryService = {
        TryBeginRecording = function(_, name) open = {mark = name, was = {}} return name end,
        FinishRecording = function(_, name, how)
            if how == Enum.FinishRecordingOperation.Commit then table.insert(done, open) else for _, w in open.was do rawget(byPath[w[1]], '_').props.Source = w[2] end end
            open = nil
        end,
        GetCanUndo = function() local last = done[#done] return last ~= nil, last and last.mark end,
        Undo = function()
            undone = table.remove(done)
            for _, w in undone.was do rawget(byPath[w[1]], '_').props.Source = w[2] end
        end,
        GetCanRedo = function() return undone ~= nil, undone and undone.mark end,
    }
    local result = call(q.edit, 'edit')
    local texts = {}
    for path, x in byPath do texts[path] = x.Source end
    say(json({result = result, texts = texts, done = done}))
    return
end
if q.read then                                  -- code that reads the log of the running test
    services.LogService = new('Configuration', 'LogService')
    METHODS.Configuration.GetLogHistory = function() return q.read end
    METHODS.RunService.IsRunning = function() return true end
    for _, r in q.read do r.messageType = Enum.MessageType[r.messageType] end
    say(json({result = call(q.code, 'log'), prints = printed}))
    return
end
onstage()
local result, asks, n = nil, {}, 0
if q.start then
    local function client(text)
        as(side)
        local got = call(text, 'client')
        as(server)
        return got
    end
    assert(client(q.start) == 'TP:started')
    local did = nil
    for _ = 1, 60 * 60 do
        tick(STEP)
        local got = client(`local q = \{act = 'poll', did = {tostring(did)}}\n` .. q.live)
        did = nil
        if got:sub(1, 10) == 'TP:result:' then result = got break end
        local k, row = got:match('^TP:ask:(%d+):(.*)$')
        if k then
            table.insert(asks, row)
            local what, a, b = row:match('^%["(%a+)",?"?([^",%]]*)"?,?"?([^",%]]*)')
            if what == 'key' then host.key(a, b == 'true') elseif what == 'kill' then host.kill()
            elseif what == 'give' then host.give(a, tonumber(b))
            elseif what == 'press' then
                as(side)
                local x = services.Players.LocalPlayer
                for step in a:gsub('^LocalPlayer%.', ''):gmatch('[^%.]+') do x = x:FindFirstChild(step) end
                as(server)
                host.press(x)
            elseif what == 'click' then
                -- the only click with a place on the screen is one on a part: the detector that stands nearest to it
                as(side)
                local best, least
                for _, d in services.Workspace:GetDescendants() do
                    if d:IsA('ClickDetector') and d.Parent:IsA('PVInstance') then
                        local p = services.Workspace.CurrentCamera:WorldToViewportPoint(d.Parent:GetPivot().Position)
                        local far = math.abs(p.X - tonumber(a)) + math.abs(p.Y - tonumber(b))
                        if not least or far < least then best, least = d, far end
                    end
                end
                as(server)
                if best then host.click(best, best.Parent) end
            end
            did = k
        end
    end
end
for _ = 1, (if q.start then 6 else 3) / STEP do tick(STEP) end
say(json({result = result, asks = asks, errors = errors, prints = heard}))
