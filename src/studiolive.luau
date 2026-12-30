-- The judge in Studio's own Play, on the client. It asks for what a script can't do (keys, mouse, server values) through a small box
-- that studioplace.py empties, and leaves its answer there. Play ends afterwards, so none of it stays.
local players, json = game:GetService('Players'), game:GetService('HttpService')
local me = players.LocalPlayer
if not me or not me.Character or not me:FindFirstChild('PlayerGui') then return 'TP:wait' end
local box = me:FindFirstChild('TerpPilotCheck')
if q.act == 'poll' then
    if not box then return 'TP:lost' end
    if q.did then box:SetAttribute('Did', q.did) end
    local result = box:GetAttribute('Result')
    if result then return 'TP:result:' .. result end
    local n = box:GetAttribute('Ask') or 0
    return if n > (box:GetAttribute('Did') or 0) then `TP:ask:{n}:{box:GetAttribute('What')}` else 'TP:wait'
end
if box then return 'TP:busy' end
box = Instance.new('Configuration')
box.Name = 'TerpPilotCheck'
box.Parent = me
local count = 0
local function ask(...)
    count += 1
    box:SetAttribute('What', json:JSONEncode({...}))
    box:SetAttribute('Ask', count)
    local since = os.clock()
    while (box:GetAttribute('Did') or 0) < count do
        if os.clock() - since > 10 then error('Studio did not take the input') end
        task.wait()
    end
end
local function path(x)
    local names = {}
    while x and x ~= me do table.insert(names, 1, x.Name) x = x.Parent end
    return 'LocalPlayer.' .. table.concat(names, '.')
end
local host = {
    run = game:GetService('RunService'), game = game, workspace = workspace, task = task, clock = os.clock, sleep = task.wait,
    key = function(name, down) ask('key', name, down) end,
    prompt = function(p) p:InputHoldBegin() task.wait(p.HoldDuration + .1) p:InputHoldEnd() end,
    click = function(_, x)
        local at = if x:IsA('BasePart') then x.Position else x:GetPivot().Position
        local p = workspace.CurrentCamera:WorldToViewportPoint(at)
        ask('click', p.X, p.Y)
    end,
    press = function(b) ask('press', path(b)) end,
    give = function(name, n) ask('give', name, n) return nil end,
    kill = function() ask('kill') end,
    write = function(b, text) b:CaptureFocus() task.wait(.1) b.Text = text task.wait(.1) b:ReleaseFocus(true) end,
    swing = function() end,                     -- the mouse press does it
    look = function(x)
        local c = workspace.CurrentCamera
        local at = if x:IsA('BasePart') then x.Position elseif x:IsA('PVInstance') then x:GetPivot().Position else nil
        if at then c.CFrame = CFrame.lookAt(c.CFrame.Position, at) end
    end,
    puffs = function() return 0 end,
}
local function judge(host, demand)
    --JUDGE--
end
task.spawn(function()
    local ok, got = pcall(judge, host, q.demand)
    box:SetAttribute('Result', json:JSONEncode(if ok then {lines = got} else {stopped = tostring(got)}))
end)
return 'TP:started'
