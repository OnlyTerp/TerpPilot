-- Plays Studio for roblox_test.py: q.calls run one after the other as Edit code. With q.start, Play begins and that client code is
-- polled as studioplace.py does it, each thing it asks for is done by the stand-in, and all is printed.
local http = new('Configuration', 'HttpService')
services.HttpService = http
METHODS.Configuration = {JSONEncode = function(_, v) return json(v) end}
make(new('Terrain'), services.Workspace)
local out, asks = {}, {}
local function call(code, name)
    local fn, why = chunk(code, name, {})
    if not fn then error(why) end
    return fn()
end
if q.before then call(q.before, 'before') end
for _, code in q.calls do table.insert(out, call(code, 'edit')) end
if not q.start then
    say(json(out))
    return
end
onstage()
local function client(code)
    as(side)
    local got = call(code, 'client')
    as(server)
    return got
end
table.insert(out, client(q.start))
local did, result = nil, nil
for _ = 1, 60 * 60 do
    tick(STEP)
    local got = client(`local q = \{act = 'poll', did = {tostring(did)}}\n` .. q.live)
    did = nil
    if got:sub(1, 10) == 'TP:result:' then result = got break end
    local n, row = got:match('^TP:ask:(%d+):(.*)$')
    if n then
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
        end
        did = n
    end
end
say(json({out = out, asks = asks, result = result, errors = errors}))
