-- Plays one demand and says yes or no to each line of it. The same file runs in the rehearsal and in Studio's Play, there on the client:
-- what the player sees is what counts. `demand` holds the lines, read by studiowish.py. `host` does what a script can't: keys, mouse and server values.
local run, game, workspace, task = host.run, host.game, host.workspace, host.task
local players = game:GetService('Players')
local me = players.LocalPlayer
local gui = me:WaitForChild('PlayerGui')
local home
local chosen, touched = {}, {}
local DEATHS = 0

local function body() return me.Character and me.Character:FindFirstChild('HumanoidRootPart') end
local function human() return me.Character and me.Character:FindFirstChildOfClass('Humanoid') end
local function alive()
    local since = host.clock()
    while not (body() and human() and human().Health > 0) and host.clock() - since < 12 do task.wait(.1) end
    return body()
end
local function plain(name) return (string.lower(name):gsub('[%s_%-]', '')) end

local PLACES = {workspace, gui, me:WaitForChild('Backpack', 3), game:GetService('Lighting'), game:GetService('SoundService'), game:GetService('Teams')}
-- Every one of that name: Coin, Coin1, Coin 2. An exact name wins over a numbered one
local function all(name)
    local exact, numbered, want = {}, {}, plain(name)
    local bare = want:gsub('s$', '')
    PLACES[3] = me:FindFirstChild('Backpack') or PLACES[3]
    for _, top in PLACES do
        for _, x in top:GetDescendants() do
            local n = plain(x.Name)
            if not x:IsA('LuaSourceContainer') and not x:IsA('UIBase') then
                if n == want then table.insert(exact, x) elseif n:gsub('%d+$', '') == want or n:gsub('%d+$', '') == bare then table.insert(numbered, x) end
            end
        end
    end
    -- a folder Lava with Lava1, Lava2 in it: the tiles are meant
    if #exact == 1 and #numbered > 1 and not exact[1]:IsA('BasePart') and numbered[1]:IsDescendantOf(exact[1]) then exact = {} end
    if #exact > 1 then                          -- the folder of the build can have the name of the thing in it
        for i = #exact, 1, -1 do if exact[i]:IsA('Folder') and exact[i].Parent == workspace then table.remove(exact, i) end end
    end
    local list = if #exact > 0 then exact else numbered
    local top = {}                              -- a sign's label may have the sign's own name: the outer one is meant
    for _, x in list do
        local inner = false
        for _, y in list do if x ~= y and x:IsDescendantOf(y) then inner = true break end end
        if not inner then table.insert(top, x) end
    end
    table.sort(top, function(a, b)
        local m, n = tonumber(a.Name:match('%d+$')) or 0, tonumber(b.Name:match('%d+$')) or 0
        return m < n
    end)
    return top
end
local function partsOf(x)
    local list = {}
    if x:IsA('BasePart') then table.insert(list, x) end
    for _, p in x:GetDescendants() do if p:IsA('BasePart') then table.insert(list, p) end end
    return list
end
local function box(x)                           -- middle and size
    if x:IsA('BasePart') then
        if #x:GetChildren() == 0 or not x:FindFirstChildWhichIsA('BasePart', true) then
            local c, s = x.CFrame, x.Size
            local r, u, l = c.RightVector, c.UpVector, c.LookVector
            return x.Position, Vector3.new(math.abs(r.X) * s.X + math.abs(u.X) * s.Y + math.abs(l.X) * s.Z, math.abs(r.Y) * s.X + math.abs(u.Y) * s.Y + math.abs(l.Y) * s.Z,
                math.abs(r.Z) * s.X + math.abs(u.Z) * s.Y + math.abs(l.Z) * s.Z)
        end
    end
    if x:IsA('Attachment') then return x.WorldPosition, Vector3.new(1, 1, 1) end
    local low, high
    local list, seen = partsOf(x), false
    for _, p in list do if p.Transparency < 1 then seen = true end end
    for _, p in list do
        if p.Transparency < 1 or not seen then
            local c, h = p.Position, p.Size / 2
            local f = p.CFrame
            local r, u, l = f.RightVector, f.UpVector, f.LookVector
            h = Vector3.new(math.abs(r.X) * h.X + math.abs(u.X) * h.Y + math.abs(l.X) * h.Z, math.abs(r.Y) * h.X + math.abs(u.Y) * h.Y + math.abs(l.Y) * h.Z, math.abs(r.Z) * h.X + math.abs(u.Z) * h.Y + math.abs(l.Z) * h.Z)
            low, high = if low then low:Min(c - h) else c - h, if high then high:Max(c + h) else c + h
        end
    end
    if low then return (low + high) / 2, high - low end
    local up = x.Parent
    if up and up ~= workspace and (up:IsA('PVInstance') or up:IsA('Attachment')) then return box(up) end
    return nil, nil
end
local function onScreen(x)
    local at = x
    while at and at ~= gui and at ~= game do
        if at:IsA('GuiObject') and not at.Visible then return false end
        if at:IsA('LayerCollector') then
            if not at.Enabled then return false end
            if at:IsA('SurfaceGui') or at:IsA('BillboardGui') then return true end
        end
        at = at.Parent
    end
    return at == gui
end
local function clear(x)                         -- how see-through a label is
    if x:IsA('TextLabel') or x:IsA('TextButton') or x:IsA('TextBox') then
        local group = x:FindFirstAncestorWhichIsA('CanvasGroup')
        return math.max(x.TextTransparency, if group then group.GroupTransparency else 0)
    end
    if x:IsA('ImageLabel') then return x.ImageTransparency end
    return x.BackgroundTransparency
end
local function there(x)
    if not x:IsDescendantOf(game) then return false end
    if x:IsA('GuiObject') then return onScreen(x) and (clear(x) < .95 or x.BackgroundTransparency < .95 or x:FindFirstChildWhichIsA('GuiObject', true) ~= nil) end
    if x:IsA('LayerCollector') then return x.Enabled end
    if x:IsA('BasePart') and x.Transparency < .95 then return true end
    if x:IsA('PVInstance') or x:IsA('Folder') then
        for _, p in partsOf(x) do if p.Transparency < .95 then return true end end
        return x:IsA('BasePart') and x.CanTouch and #x:GetChildren() > 0 and x:FindFirstChildWhichIsA('LayerCollector') ~= nil
    end
    if x:IsA('Light') or x:IsA('ParticleEmitter') or x:IsA('Highlight') or x:IsA('Fire') or x:IsA('Smoke') or x:IsA('Sparkles') or x:IsA('Beam') or x:IsA('Trail') then return x.Enabled end
    return true
end
local function words(x)                         -- the text on it
    local list = {}
    local function add(t)
        if (t:IsA('TextLabel') or t:IsA('TextButton') or t:IsA('TextBox')) and clear(t) < .9 and t.Visible then table.insert(list, (t.Text:gsub('<[^>]+>', ''))) end
        if t:IsA('ProximityPrompt') then table.insert(list, t.ActionText .. ' ' .. t.ObjectText) end
        if t:IsA('Humanoid') and t.DisplayName ~= '' then table.insert(list, t.DisplayName) end
    end
    if x:IsA('StringValue') or x:IsA('IntValue') or x:IsA('NumberValue') then return tostring(x.Value) end
    add(x)
    for _, t in x:GetDescendants() do add(t) end
    return table.concat(list, ' ')
end
local function screen()
    local list = {}
    for _, t in gui:GetDescendants() do
        if (t:IsA('TextLabel') or t:IsA('TextButton') or t:IsA('TextBox')) and clear(t) < .9 and onScreen(t) and t:FindFirstAncestorWhichIsA('ScreenGui') then table.insert(list, (t.Text:gsub('<[^>]+>', ''))) end
    end
    return table.concat(list, ' | ')
end

-- What people call it. A shade can have two names
local function called(c)
    local h, s, v = c:ToHSV()
    local names = {}
    local function say(name, yes) if yes then names[name] = true end end
    say('black', v < .22) say('white', s < .16 and v > .78) say('grey', s < .2 and v > .15 and v < .85) say('silver', s < .2 and v > .5 and v < .92)
    if s < .12 or v < .1 then return names end
    say('red', h < .045 or h > .93) say('orange', h > .025 and h < .13 and v > .5) say('yellow', h > .1 and h < .2) say('gold', h > .08 and h < .18 and v > .5) say('brown', (h < .13 or h > .97) and v < .72)
    say('green', h > .19 and h < .48) say('lime', h > .17 and h < .4 and v > .6) say('teal', h > .42 and h < .56) say('cyan', h > .43 and h < .58) say('blue', h > .47 and h < .74)
    say('purple', h > .69 and h < .88) say('pink', h > .8 and v > .55 or (h < .04 or h > .9) and s < .7 and v > .75) say('magenta', h > .78 and h < .95) say('beige', h > .05 and h < .18 and s < .5 and v > .6)
    say('tan', h > .04 and h < .16 and s < .6 and v > .5) say('turquoise', h > .43 and h < .55) say('violet', h > .68 and h < .86)
    return names
end
local function paints(x)
    local list = {}
    local function add(p)
        if p:IsA('BasePart') and p.Transparency < .95 then table.insert(list, p.Color)
        elseif p:IsA('TextLabel') or p:IsA('TextButton') or p:IsA('TextBox') then table.insert(list, p.TextColor3) if p.BackgroundTransparency < .9 then table.insert(list, p.BackgroundColor3) end
        elseif p:IsA('GuiObject') and p.BackgroundTransparency < .9 then table.insert(list, p.BackgroundColor3)
        elseif p:IsA('Light') or p:IsA('Fire') or p:IsA('Smoke') or p:IsA('UIStroke') then if p.Enabled then table.insert(list, p.Color) end
        elseif p:IsA('Highlight') then table.insert(list, p.FillColor) table.insert(list, p.OutlineColor)
        elseif (p:IsA('ParticleEmitter') or p:IsA('Trail') or p:IsA('Beam') or p:IsA('UIGradient')) and p.Enabled then for _, k in p.Color.Keypoints do table.insert(list, k.Value) end end
    end
    add(x)
    for _, p in x:GetDescendants() do add(p) end
    return list
end

local function sounds(x)
    if x:IsA('Sound') then return {x} end
    local list = {}
    for _, s in x:GetDescendants() do if s:IsA('Sound') then table.insert(list, s) end end
    return list
end
local begun, stepped = {}, 0                   -- when each sound last began, and when his last step was
local function plays(list)
    for _, s in list do
        if s.SoundId ~= '' and s.Volume > 0 and (s.IsPlaying and s.Looped or begun[s] and begun[s] >= stepped and host.clock() - begun[s] < 1.2) then return true end
    end
    return false
end
local function hear(s) if s:IsA('Sound') then s.Played:Connect(function() begun[s] = host.clock() end) if s.IsPlaying then begun[s] = host.clock() end end end
local function sparks(x)
    local function on(p)
        if p:IsA('ParticleEmitter') then return p.Enabled and p.Rate > 0 or (host.puffs(p) or 0) > 0 end
        return (p:IsA('Fire') or p:IsA('Smoke') or p:IsA('Sparkles') or p:IsA('Trail') or p:IsA('Beam')) and p.Enabled
    end
    if on(x) then return true end
    for _, p in x:GetDescendants() do if on(p) then return true end end
    return false
end
local function glows(x)
    local function on(p) return p:IsA('Light') and p.Enabled and p.Brightness > 0 or p:IsA('Highlight') and p.Enabled or p:IsA('BasePart') and p.Material == Enum.Material.Neon and p.Transparency < .95 end
    if on(x) then return true end
    for _, p in x:GetDescendants() do if on(p) then return true end end
    return false
end
local first = {}                                -- how each looked when play began
local open
local function start(x) if x:IsA('PVInstance') or x:IsA('Folder') then open(x) end end
function open(x)                                -- can he get through where it stood: one solid piece is gone, passable, or out of its place
    if not there(x) then return true end
    local list = partsOf(x)
    if #list == 0 then return x:IsA('GuiObject') or x:IsA('LayerCollector') end
    local any = false
    for _, p in list do
        local was = first[p]
        if not was then
            was = {frame = p.CFrame, solid = p.CanCollide and p.Transparency < .95}
            first[p] = was
        end
        if p.CanCollide then any = true end
        if was.solid then
            local by = was.frame:PointToObjectSpace(p.Position)
            local s = p.Size
            if not p.CanCollide or math.abs(by.X) > math.max(s.X, 1) * .6 or math.abs(by.Y) > math.max(s.Y, 1) * .6 or math.abs(by.Z) > math.max(s.Z, 1.5) * .9 or p.CFrame.LookVector:Dot(was.frame.LookVector) < .6 then return true end
        end
    end
    return not any
end

local function stat(name)
    local want = plain(name)
    if want:sub(1,5) == 'board' then
        local stats = me:FindFirstChild('leaderstats')
        if stats then
            for _, v in stats:GetChildren() do
                if v:IsA('ValueBase') and plain(v.Name) == want:sub(6) then return v.Value end
            end
        end
        return nil
    end
    local function search(top)
        for _, v in top:GetDescendants() do if v:IsA('ValueBase') and plain(v.Name) == want then return v.Value end end
        for k, v in top:GetAttributes() do if plain(k) == want then return v end end
        return nil
    end
    local v = search(me)
    if v == nil and me.Character then v = search(me.Character) end
    return v
end
local shakes, before = 0, nil
local mine = {
    health = function() return if human() then human().Health else 0 end,
    maxhealth = function() return if human() then human().MaxHealth else 0 end,
    speed = function() return if human() then human().WalkSpeed else 0 end,
    jump = function()
        local h = human()
        if not h then return 0 end
        return if h.UseJumpPower then h.JumpPower ^ 2 / (2 * workspace.Gravity) else h.JumpHeight
    end,
    height = function() return if body() then body().Position.Y - 3 else nil end,
    y = function() return if body() then body().Position.Y - 3 else nil end,
    x = function() return if body() then body().Position.X else nil end,
    z = function() return if body() then body().Position.Z else nil end,
    moving = function() return if body() then body().Position else nil end, turn = function() return if body() then body().CFrame else nil end,
    velocity = function() return if body() then body().AssemblyLinearVelocity.Magnitude else 0 end,
    dead = function() return not human() or human().Health <= 0 end,
    deaths = function() return DEATHS end,
    sitting = function() return human() ~= nil and human().SeatPart ~= nil end,
    weight = function()                         -- how much of the usual gravity he feels, in percent
        local r = body()
        local lift = r and r:FindFirstChildOfClass('VectorForce')
        return if lift and lift.Enabled then 100 - lift.Force.Y / (r.AssemblyMass * workspace.Gravity) * 100 else 100
    end,
    team = function() return if me.Team then me.Team.Name else 'none' end,
    sparks = function()                         -- on him, or at his feet
        if not me.Character then return false end
        if sparks(me.Character) then return true end
        local r = body()
        for _, p in workspace:GetDescendants() do
            if p:IsA('ParticleEmitter') and r then
                local at = p.Parent:IsA('Attachment') and p.Parent.WorldPosition or p.Parent:IsA('BasePart') and p.Parent.Position
                if at and (at - r.Position).Magnitude < 7 and sparks(p) then return true end
            end
        end
        return false
    end,
    glows = function() return me.Character ~= nil and glows(me.Character) end,
    held = function() local t = me.Character and me.Character:FindFirstChildOfClass('Tool') return if t then t.Name else 'nothing' end,
    tools = function()
        local list = {}
        for _, top in {me.Character, me:FindFirstChild('Backpack')} do for _, t in top:GetChildren() do if t:IsA('Tool') then table.insert(list, t.Name) end end end
        return table.concat(list, ', ')
    end,
    facing = function() return if body() then math.deg(math.atan2(-body().CFrame.LookVector.X, -body().CFrame.LookVector.Z)) else 0 end,
    size = function() local _, s = box(me.Character) return s and s.Y end,
    color = function() return if me.Character then paints(me.Character) else {} end,
}
local lighting = game:GetService('Lighting')
local other = {
    sky = {time = function() return lighting.ClockTime end, dark = function() return lighting.ClockTime < 6.2 or lighting.ClockTime > 17.8 end, fog = function() return lighting.FogEnd end, brightness = function() return lighting.Brightness end},
    camera = {shaking = function() return shakes > 3 end, fov = function() return workspace.CurrentCamera.FieldOfView end, locked = function() return workspace.CurrentCamera.CameraType == Enum.CameraType.Scriptable end},
    screen = {text = screen, number = function() return tonumber(screen():match('%-?%d+%.?%d*')) end},
    sound = {playing = function()
        for _, top in PLACES do if plays(sounds(top)) then return true end end
        return me.Character ~= nil and plays(sounds(me.Character))
    end},
}
local function short(n) return math.floor(n * 100 + .5) / 100 end
local function component(x, class)
    return if x:IsA(class) then x else x:FindFirstChildWhichIsA(class, true)
end
local function setting(class, key)
    return function(x)
        local item = component(x, class)
        if item then return item[key] end
        return nil
    end
end
local fact = {
    there = there, gone = function(x) return not there(x) end, open = open,
    x = function(x) local p = box(x) return p and p.X end, y = function(x) local p = box(x) return p and p.Y end, z = function(x) local p = box(x) return p and p.Z end,
    top = function(x) local p, s = box(x) return p and p.Y + s.Y / 2 end, bottom = function(x) local p, s = box(x) return p and p.Y - s.Y / 2 end,
    height = function(x) if x:IsA('GuiObject') then return x.AbsoluteSize.Y end local _, s = box(x) return s and s.Y end,
    width = function(x) if x:IsA('GuiObject') then return x.AbsoluteSize.X end local _, s = box(x) return s and math.max(s.X, s.Z) end,
    depth = function(x) local _, s = box(x) return s and math.min(s.X, s.Z) end,
    size = function(x) if x:IsA('GuiObject') then return x.AbsoluteSize.X * x.AbsoluteSize.Y elseif x:IsA('TextLabel') then return x.TextSize end local _, s = box(x) return s and s.X * s.Y * s.Z end,
    turn = function(x)                          -- any piece of it counts, so an arm that swings does too
        if x:IsA('GuiObject') then return x.Rotation end
        local list = partsOf(x)
        if #list < 2 then return list[1] and list[1].CFrame end
        local sum = Vector3.zero
        for i, p in list do sum += (p.CFrame.LookVector + p.CFrame.UpVector * 1.3) * (1 + i % 5 / 7) end
        return sum
    end,
    moving = function(x)                        -- any piece of it counts
        if x:IsA('GuiObject') then return Vector3.new(x.AbsolutePosition.X, x.AbsolutePosition.Y, 0) / 10 end
        local list = partsOf(x)
        if #list == 0 then return (box(x)) end
        local sum = Vector3.zero                -- swaying in its place is moving too
        for i, p in list do sum += (p.Position + p.CFrame.LookVector * 2 + p.CFrame.UpVector * 3) * (1 + i % 7 / 10) end
        return sum / math.min(#list, 8)
    end, distance = function(x) local p = box(x) return p and body() and (p - body().Position).Magnitude end,
    color = paints, material = function(x) local list = {} for _, p in partsOf(x) do table.insert(list, p.Material.Name) end return table.concat(list, ' ') end,
    transparency = function(x) if x:IsA('GuiObject') then return clear(x) end local p = partsOf(x)[1] return p and p.Transparency end,
    solid = function(x) for _, p in partsOf(x) do if p.CanCollide then return true end end return false end,
    text = words, number = function(x) return tonumber((words(x):gsub('(%d):(%d%d)', function(a, b) return tostring(tonumber(a) * 60 + tonumber(b)) end)):match('%-?%d+%.?%d*')) end,
    glows = glows, light = glows, sparks = sparks, playing = function(x) return plays(sounds(x)) end, on = function(x) return there(x) and (glows(x) or sparks(x) or plays(sounds(x))) end,
    health = function(x)
        local h = if x:IsA('Humanoid') then x else x:FindFirstChildWhichIsA('Humanoid', true)
        if h then return h.Health end
        return x:GetAttribute('Health')
    end,
    rate = setting('ParticleEmitter', 'Rate'), pitch = setting('Sound', 'PlaybackSpeed'), volume = setting('Sound', 'Volume'),
    brightness = setting('Light', 'Brightness'), range = setting('PointLight', 'Range'), fontsize = setting('TextLabel', 'TextSize'),
    friction = function(x)
        local p = component(x, 'BasePart')
        local custom = p and p.CustomPhysicalProperties
        return custom and custom.Friction
    end,
    velocity = function(x)
        local p = component(x, 'BasePart')
        return p and p.AssemblyLinearVelocity.Magnitude
    end,
    speed = function(x)
        local h, e = component(x, 'Humanoid'), component(x, 'ParticleEmitter')
        if h then return h.WalkSpeed end
        if e then return (e.Speed.Min + e.Speed.Max) / 2 end
        return nil
    end,
    tint = function(x) return if x:IsA('ColorCorrectionEffect') then {x.TintColor} else nil end,
    moon = function(x) return if x:IsA('Sky') then x.MoonAngularSize else nil end,
    dimmed = function(x) return if x:IsA('ParticleEmitter') then x.LocalTransparencyModifier else nil end,
    sees = function(x) local head = x:FindFirstChild('Head', true) return head and head.Transparency end,
    parts = function(x) return #partsOf(x) end, class = function(x) return x.ClassName end,
    value = function(x) if x:IsA('ValueBase') then return x.Value end return nil end,
}

-- One reading: a list of values, one for each thing of that name
local function read(who, what, picked, otherName)
    if who == 'me' then
        local f = mine[string.lower(what)]
        local v
        if f then v = f() else v = stat(what) end
        return {if v == nil then 'nothing' else v}
    elseif other[who] then
        return {other[who][string.lower(what)]()}
    end
    if what == 'times' then                     -- the block itself, not the coins in it
        for _, x in workspace:GetDescendants() do if x:GetAttribute('Times') and plain(x.Name) == plain(who) then return {x:GetAttribute('Times')} end end
        return {if #all(who) > 0 then 0 else 'nothing'}
    end
    local list = all(who)
    if otherName then
        local targets = all(otherName)
        -- A flock's distance to a group means each member's distance to its nearest target.
        if #targets == 0 or #list == 0 then return {'nothing'} end
        local distances = {}
        for _, x in list do
            local a, closest = box(x), math.huge
            if not a then return {'nothing'} end
            for _, y in targets do
                local b = box(y)
                if b and x ~= y then closest = math.min(closest, (a - b).Magnitude) end
            end
            if closest == math.huge then return {'nothing'} end
            table.insert(distances, closest)
        end
        return distances
    end
    if what == 'count' then
        local n = 0
        for _, x in list do if there(x) then n += 1 end end
        return {n}
    elseif what == 'gap' then                   -- from each to the next one, edge to edge
        local gaps = {}
        for i = 2, #list do
            local a, s = box(list[i - 1])
            local b, t = box(list[i])
            local d = b - a
            local far = Vector3.new(math.max(0, math.abs(d.X) - (s.X + t.X) / 2), 0, math.max(0, math.abs(d.Z) - (s.Z + t.Z) / 2)).Magnitude
            table.insert(gaps, far)
        end
        return gaps
    end
    if picked and #list > 1 or picked and #list == 0 then list = {picked} end
    if #list == 0 then
        if what == 'value' or what == 'number' then     -- a number the game keeps for him, and no thing
            local v = stat(who)
            if v ~= nil then return {v} end
        end
        if picked == nil and (what == 'there' or what == 'gone' or what == 'open') then return {what ~= 'there'} end
        return {'nothing'}
    end
    local values = {}
    for _, x in list do
        local f = fact[what]
        local v
        if f then v = f(x) else v = x:GetAttribute(what) end
        if v ~= nil then table.insert(values, v) end
    end
    return if #values == 0 then {'nothing'} else values
end
local function same(a, b)
    if typeof(a) ~= typeof(b) then return false end
    if typeof(a) == 'number' then return math.abs(a - b) < .02 end
    if typeof(a) == 'Vector3' then return (a - b).Magnitude < .05 end
    if typeof(a) == 'CFrame' then return a.LookVector:Dot(b.LookVector) > .9998 and a.UpVector:Dot(b.UpVector) > .9998 end
    if typeof(a) == 'table' then
        if #a ~= #b then return false end
        for i = 1, #a do if math.abs(a[i].R - b[i].R) + math.abs(a[i].G - b[i].G) + math.abs(a[i].B - b[i].B) > .06 then return false end end
        return true
    end
    return a == b
end
local MATERIAL = {lava = 'CrackedLava', wood = 'Wood', metal = 'Metal', stone = 'Slate', brick = 'Brick', ice = 'Ice', glass = 'Glass', neon = 'Neon', grass = 'Grass', sand = 'Sand', plastic = 'Plastic', rock = 'Rock', snow = 'Snow'}
local function fits(v, line)                    -- one value against what is wanted
    local want, op = line.want, line.op
    if typeof(v) == 'table' then                -- colours
        for _, c in v do if called(c)[string.lower(tostring(want))] then return true end end
        return false
    end
    if op == '>=' or op == '<=' or op == '>' or op == '<' then
        if type(v) ~= 'number' or type(want) ~= 'number' then return false end
        return if op == '>=' then v >= want - .02 elseif op == '<=' then v <= want + .02 elseif op == '>' then v > want else v < want
    end
    if type(v) == 'boolean' then return v == (want == true) end
    if type(want) == 'number' then return type(v) == 'number' and math.abs(v - want) <= math.max(.05, line.slack or 0) end
    if type(v) == 'number' then return false end
    local have, text = string.lower(tostring(v)), string.lower(tostring(want))
    if line.what == 'material' then
        return have:find(text, 1, true) ~= nil or MATERIAL[text] ~= nil and have:find(string.lower(MATERIAL[text]), 1, true) ~= nil
    end
    if text == '' then return have == '' end
    if op == 'contains' then return have:gsub('%s+', ' '):find(text:gsub('%s+', ' '), 1, true) ~= nil end
    return have == text or line.what ~= 'held' and have:find(text, 1, true) ~= nil
end
local function tell(values)
    local list = {}
    for i, v in values do
        if i > 5 then table.insert(list, '...') break end
        if typeof(v) == 'number' then v = short(v) elseif typeof(v) == 'boolean' then v = if v then 'yes' else 'no'
        elseif typeof(v) == 'Vector3' then v = `at {short(v.X)}, {short(v.Y)}, {short(v.Z)}` elseif typeof(v) == 'CFrame' then v = 'turned ' .. short(math.deg(math.atan2(-v.LookVector.X, -v.LookVector.Z)))
        elseif typeof(v) == 'table' then
            local names = {}
            for j, c in v do if j <= 4 then for n in called(c) do names[n] = true end end end
            local all = {}
            for n in names do table.insert(all, n) end
            table.sort(all)
            v = table.concat(all, '/')
        end
        table.insert(list, tostring(v))
    end
    return table.concat(list, ', ')
end

local met = {}                                  -- the parts he ran into, for the one who has to find the fault
-- What was seen since the last thing he did
local watch, sampling = {}, true
local function sample()
    for _, w in watch do
        local now = read(w.line.who, w.line.what, chosen[w.line.who], w.line.other)
        w.last = now
        if w.line.with then w.line.want = read(w.line.with[1], w.line.with[2], chosen[w.line.with[1]])[1] end
        local differs = #now ~= #w.base
        for i, v in now do
            if w.base[i] == nil or not same(v, w.base[i]) then differs = true end
            if fits(v, w.line) and (w.base[i] == nil or not fits(w.base[i], w.line)) then w.hit = true end
            if type(v) == 'number' and type(w.base[i]) == 'number' then
                -- the way up and the way down since the step, so a jump rises and then falls
                w.top, w.low = math.max(w.top or w.base[i], v), math.min(w.low or w.base[i], v)
                w.most, w.least = math.max(w.most or 0, v - w.low), math.min(w.least or 0, v - w.top)
            end
        end
        if differs then w.differs = true end
        local fresh = w.prior == nil or #w.prior ~= #now
        for i, v in now do if not fresh and not same(v, w.prior[i]) then fresh = true end end
        if fresh then w.moved = host.clock() end
        w.prior = now
    end
end
local lastShake, lastRoot
run.RenderStepped:Connect(function()
    local c, r = workspace.CurrentCamera.CFrame, body()
    if r and lastShake and lastRoot and (r.Position - lastRoot).Magnitude < .01 then
        shakes = if (c.Position - lastShake.Position).Magnitude > .02 or c.LookVector:Dot(lastShake.LookVector) < .99999 then math.min(shakes + 2, 10) else math.max(0, shakes - 1)
    end
    lastShake, lastRoot = c, r and r.Position
end)
local lastSample = 0
run.Heartbeat:Connect(function()
    if sampling and host.clock() - lastSample > .045 then
        lastSample = host.clock()
        sample()
    end
end)
local function watchHuman(c)
    local h = c:WaitForChild('Humanoid', 5)
    if h then h.Died:Connect(function() DEATHS += 1 end) end
    for _, p in c:GetChildren() do if p:IsA('BasePart') then p.Touched:Connect(function(o) if o.Name ~= 'Baseplate' and not o:IsDescendantOf(c) then met[o.Name] = o end end) end end
end
me.CharacterAdded:Connect(watchHuman)
for _, x in game:GetDescendants() do hear(x) end
game.DescendantAdded:Connect(hear)
if me.Character then task.spawn(watchHuman, me.Character) end

local ONE = {text = true, number = true, there = true, glows = true, sparks = true, playing = true, on = true}
local function every(values, line)
    if #values == 0 then return false end
    if ONE[line.what] and line.want ~= false then       -- a sign and a line on the screen of the same name: one that says so is enough
        for _, v in values do if fits(v, line) then return true end end
        return false
    end
    for _, v in values do if not fits(v, line) then return false end end
    return true
end
local function check(w)                         -- yes, no, or nil while it may still come
    local line, now = w.line, w.last
    local op = line.op
    if (op == 'grows' or op == 'shrinks') and #w.base < 2 then op = if op == 'grows' then 'rises' else 'falls' end
    if op == 'stays' then return if w.differs then false else nil end
    if op == 'still' then return if host.clock() - w.moved >= .4 then true else nil end      -- it may have moved before, now it rests
    if op == 'changes' then return if w.differs then true else nil end
    if op == 'becomes' then return if w.hit then true else nil end
    if op == 'rises' or op == 'falls' then
        local sign = if op == 'rises' then 1 else -1
        local far = if sign > 0 then w.most or 0 else -(w.least or 0)
        if line.least then return if far >= line.by - .05 then true else nil end
        if line.by then
            for i, v in now do if type(v) == 'number' and type(w.base[i]) == 'number' and math.abs((v - w.base[i]) * sign - line.by) <= line.slack then return true end end
            return nil
        end
        return if far > line.slack then true else nil
    end
    if op == 'grows' or op == 'shrinks' then
        for i = 2, #now do
            if type(now[i]) ~= 'number' or type(now[i - 1]) ~= 'number' then return false end
            if op == 'grows' and now[i] <= now[i - 1] + .01 or op == 'shrinks' and now[i] >= now[i - 1] - .01 then return false end
        end
        return #now > 1
    end
    if line.never then
        for _, v in now do if fits(v, line) then return nil end end
        return true
    end
    return if every(now, line) then true else nil
end

local reason
local function nearest(name)
    local best, far
    for _, x in all(name) do
        local p = box(x)
        if x:IsA('GuiObject') then if onScreen(x) then return x end best = best or x elseif p and (there(x) or not best) then
            local d = if body() then (p - body().Position).Magnitude else 0
            if not far or d < far or not there(best) then best, far = x, d end
        elseif not best then best = x end
    end
    return best
end
local PLACED = {x = true, y = true, z = true, height = true, velocity = true, distance = true}
local function put(at)
    local r = alive()
    if not r then return end
    r.AssemblyLinearVelocity = Vector3.zero
    me.Character:PivotTo(CFrame.new(at) * (r.CFrame - r.Position))
    if human() then human():MoveTo(at) end      -- or he goes on to where he was walking
    for _, w in watch do                        -- being set down there is no jump and no fall
        if PLACED[string.lower(w.line.what)] and (w.line.who == 'me' or w.line.what == 'distance') then
            w.base = read(w.line.who, w.line.what, chosen[w.line.who], w.line.other)
            w.top, w.low, w.most, w.least, w.hit, w.differs = nil, nil, nil, nil, nil, nil
        end
    end
end
local function cast(from, way, skip)
    local p = RaycastParams.new()
    local out = table.clone(skip or {})
    for _, other_ in players:GetPlayers() do table.insert(out, other_.Character) end      -- nobody stands in his way
    p.FilterDescendantsInstances = out
    p.RespectCanCollide = true
    return workspace:Raycast(from, way, p)
end
local function ground(at, skip) local hit = cast(at + Vector3.new(0, 6, 0), Vector3.new(0, -400, 0), skip) return hit and hit.Position.Y end
local function beside(x, gap)                   -- a place to stand next to it, on some ground, looking at it
    local at, size = box(x)
    for _, way in {Vector3.zAxis, Vector3.xAxis, -Vector3.zAxis, -Vector3.xAxis} do
        local far = math.abs(way.X) * size.X / 2 + math.abs(way.Z) * size.Z / 2 + gap
        local spot = at + way * far
        local floor = ground(Vector3.new(spot.X, at.Y, spot.Z), {x})
        if floor and floor > at.Y - size.Y / 2 - 8 and floor < at.Y + size.Y / 2 + 3 and not cast(Vector3.new(spot.X, floor + 3, spot.Z), -way * math.max(gap - 1.2, .1), {x}) then
            return Vector3.new(spot.X, floor + 3.05, spot.Z), way
        end
    end
    return at + Vector3.new(0, size.Y / 2 + 3.2, 0), Vector3.zAxis
end
local function face(x)
    local at, r = box(x), body()
    if r and at then
        local flat = Vector3.new(at.X, r.Position.Y, at.Z)
        if (flat - r.Position).Magnitude > .2 then me.Character:PivotTo(CFrame.lookAt(r.Position, flat)) end
        host.look(x)
    end
end
local function walk(to, limit, close, upto)
    local since, was, stuck = host.clock(), nil, 0
    while host.clock() - since < limit do
        local at = if typeof(to) == 'Instance' then box(to) else to
        local r, h = body(), human()
        if not r or not h or not at or upto and upto() then break end
        if (Vector3.new(at.X, 0, at.Z) - Vector3.new(r.Position.X, 0, r.Position.Z)).Magnitude < close then break end
        h:MoveTo(at)
        task.wait(.1)
        if not upto and body() then             -- a rim or a low wall: anybody would hop over it
            if was and (body().Position - was).Magnitude < .3 then stuck += 1 elseif stuck < 5 then stuck = 0 end
            was = body().Position
            if stuck == 4 then host.key('Space', true) task.wait(.1) host.key('Space', false) stuck = 5 end
            if stuck > 12 then break end
        end
    end
    if human() and body() then human():MoveTo(body().Position) end
end
local blocked
local function touch(x, hold)
    local at, size = box(x)
    if not at then return `{x.Name} has no body that a player could touch` end
    alive()
    table.clear(met)
    blocked = nil
    if x:IsA('Tool') and x.Parent == me.Character then return nil end
    local solid = fact.solid(x)
    local top = at.Y + size.Y / 2
    local wall = solid and size.Y >= 5 and math.min(size.X, size.Z) <= 4
    local zone                                  -- a portal, a gate of light: the piece that one walks into
    for _, p in partsOf(x) do
        if not p.CanCollide and p.CanTouch and p.Size.Y >= 3 and p.Size.X * p.Size.Y * p.Size.Z >= 20 and (not zone or p.Size.Magnitude > zone.Size.Magnitude) then zone = p end
    end
    local stage                                 -- something with a roof: the floor inside is where one stands
    if hold and #partsOf(x) > 1 then
        for _, p in partsOf(x) do
            local y = p.Position.Y + p.Size.Y / 2
            if p.CanCollide and p.Size.X >= 3 and p.Size.Z >= 3 and (not stage or y < stage.Position.Y + stage.Size.Y / 2) and not cast(Vector3.new(p.Position.X, y + .3, p.Position.Z), Vector3.new(0, 4.6, 0)) then stage = p end
        end
    end
    if stage then
        put(stage.Position + Vector3.new(0, stage.Size.Y / 2 + 3.2, 0))
        task.wait(.15)
    elseif x:FindFirstChildWhichIsA('Humanoid', true) then
        put(at + Vector3.new(0, .5, 2)) task.wait(.05) walk(x, 1.5, .5)
    elseif zone and solid then
        put(Vector3.new(zone.Position.X, (ground(zone.Position, {zone}) or zone.Position.Y - 3) + 3.05, zone.Position.Z))
    elseif not solid then
        for _, o in {{0, 0}, {.4, 0}, {-.4, 0}, {0, .4}, {0, -.4}, {.44, .44}, {-.44, .44}, {.44, -.44}, {-.44, -.44}} do
            local spot = at + Vector3.new(size.X * o[1], 0, size.Z * o[2])      -- a pool with something built over its middle
            if math.min(size.X, size.Z) < 8 or (ground(spot) or at.Y) <= top + .1 then at = spot break end
        end
        put(Vector3.new(at.X, math.max(at.Y, (ground(at) or at.Y - 3) + 2.95), at.Z))
    elseif not wall and not cast(Vector3.new(at.X, top + .3, at.Z), Vector3.new(0, 4, 0), {x}) then
        put(Vector3.new(at.X, top + 3.4, at.Z))
        local since, y = host.clock(), nil
        repeat task.wait(.03) until not body() or host.clock() - since > .5 or human() and human().FloorMaterial ~= Enum.Material.Air
    else
        local spot, way = beside(x, 2.6)
        put(spot)
        task.wait(.05)
        local function hit()                    -- something of it that is really in his way, no trim on the floor
            for _, o in met do
                if o.Parent and o.CanCollide and (o == x or o:IsDescendantOf(x)) and o.Position.Y + o.Size.Y / 2 > spot.Y - 1.5 then return true end
            end
            return false
        end
        local high = at.Y - size.Y / 2 > spot.Y + 1.7      -- over his head: he jumps for it
        if high then
            for _ = 1, 3 do
                if hit() then break end
                put(at * Vector3.new(1, 0, 1) + way * 1.2 + Vector3.new(0, spot.Y, 0))
                host.key('Space', true) task.wait(.1) host.key('Space', false) task.wait(.7)
            end
        else walk(x, 1.2, .5, hit) end
        blocked = nil
        if not hit() and (body() and (Vector3.new(at.X, body().Position.Y, at.Z) - body().Position).Magnitude > 1.5) then
            for n, o in met do if o.Parent and o.CanCollide and o.Position.Y + o.Size.Y / 2 > spot.Y - 1.5 and not o:IsDescendantOf(x) then blocked = `{n} is in the way, so he can't reach {x.Name}` end end
        end
        if way and hit() and not hold and body() and (body().Position - spot).Magnitude < 7 then put(spot + way * 1.5) end      -- one step back, or he stands in the doorway when it shuts
    end
    return nil
end
local function find(x, class)
    if x:IsA(class) then return x end
    local inner = x:FindFirstChildWhichIsA(class, true)
    if inner then return inner end
    local up = x.Parent
    return if up and up ~= workspace and up:IsA('PVInstance') then up:FindFirstChildWhichIsA(class) else nil
end
local acts
acts = {
    touch = function(line, x) return touch(x) end,
    cross = function(line, x)
        -- Jump and land on the next platform. Unlike touch/walk, no placement fallback is allowed.
        local at, size = box(x)
        if not at or not alive() then return 'there is no platform or player' end
        local actor = human()
        local since = host.clock()
        while host.clock() - since < 25 and human() == actor and actor.Health > 0 and body() do
            at = box(x)                         -- up to the edge first; a moving one is awaited there, one that is gone too
            local far = at - body().Position
            local reach = Vector3.new(math.max(0, math.abs(far.X) - size.X / 2), 0, math.max(0, math.abs(far.Z) - size.Z / 2)).Magnitude
            local way = Vector3.new(far.X, 0, far.Z).Unit
            local feet, ahead = body().Position.Y - 3, ground(body().Position + way * 1.1 - Vector3.new(0, 5, 0))
            local edge = not ahead or ahead < feet - .6
            if reach < (if edge then 8.5 else 3) and there(x) and fact.solid(x) then break end
            actor:MoveTo(if edge then body().Position else at)
            task.wait(.04)
        end
        if human() ~= actor or actor.Health <= 0 or not body() then return 'the player died' end
        actor:MoveTo(at)
        host.key('Space', true)
        task.wait(.1)
        host.key('Space', false)
        since = host.clock()
        local was = body() and body().Position
        while host.clock() - since < 2 do
            if human() ~= actor or actor.Health <= 0 or not body() then return 'the player died' end
            if (body().Position - was).Magnitude > 12 and (body().Position - at).Magnitude > 12 then return end      -- a portal on it took him away; the check after this one says if it was that
            was = body().Position
            at = box(x)
            actor:MoveTo(at)
            local delta = body().Position - at
            if math.abs(delta.X) < 2 and math.abs(delta.Z) < 2 and actor.FloorMaterial ~= Enum.Material.Air and delta.Y > size.Y/2+2 then
                task.wait(.25)
                return
            end
            task.wait(.05)
        end
        return `could not jump to {x.Name}`
    end,
    stand = function(line, x) local bad = touch(x, true) if line.n then task.wait(line.n) end return bad end,
    leave = function()
        local far = home + Vector3.new(0, .3, 75)
        put(if body() and (body().Position - far).Magnitude < 20 then home + Vector3.new(75, .3, 0) else far)
    end,
    stroll = function(line) alive() walk(body().Position + Vector3.new(0, 0, (line.n or 15) + 3), 10, 1) end,
    walk = function(line, x)
        local at, size = box(x)
        if not at then return `{x.Name} has no place to walk to` end
        alive()
        local close = math.max(1.5, math.min(size.X, size.Z) / 2 - .5)
        walk(x, 10, close)
        local r = body()
        if r and (Vector3.new(at.X, 0, at.Z) - Vector3.new(r.Position.X, 0, r.Position.Z)).Magnitude > close + 1 then return touch(x, true) end      -- a person finds a way round
        return nil
    end,
    near = function(line, x) local at = beside(x, line.n or 4) put(at) face(x) end,
    use = function(line, x)
        alive()
        if x:IsA('Tool') then acts.equip(line, x) task.wait(.1) return acts.swing(line, x) end
        local prompt, click, button = find(x, 'ProximityPrompt'), find(x, 'ClickDetector'), find(x, 'GuiButton')
        if button and (button:IsDescendantOf(gui) or x:IsA('GuiObject')) then
            if not onScreen(button) then return `{x.Name} is not on the screen, so it can't be pressed` end
            host.press(button)
            task.wait(.1)
        elseif prompt then
            if not prompt.Enabled then return `the prompt of {x.Name} is off` end
            local holder = prompt.Parent
            put((beside(if holder:IsA('BasePart') then holder else x, math.min(3, prompt.MaxActivationDistance / 2)))) face(x)
            task.wait(.15)
            host.prompt(prompt)
            task.wait(prompt.HoldDuration + .1)
        elseif click then put((beside(x, 5))) face(x) task.wait(.1) host.click(click, x)
        elseif button then put((beside(x, 5))) face(x) task.wait(.1) host.press(button)
        elseif x:FindFirstChildWhichIsA('Seat', true) or x:FindFirstChildWhichIsA('VehicleSeat', true) or x:IsA('Seat') or x:IsA('VehicleSeat') then
            local seat = if x:IsA('Seat') or x:IsA('VehicleSeat') then x else x:FindFirstChildWhichIsA('VehicleSeat', true) or x:FindFirstChildWhichIsA('Seat', true)
            put(seat.Position + Vector3.new(0, 3.4, 0))
            task.wait(.5)
        else return `{x.Name} can't be used: it has no ProximityPrompt, ClickDetector or button` end
        return nil
    end,
    press = function(line) alive() host.key(line.key, true) task.wait(line.n or .12) host.key(line.key, false) end,
    hold = function(line) alive() host.key(line.key, true) end,
    release = function(line) host.key(line.key, false) end,
    jump = function(line) alive() host.key('Space', true) task.wait(.1) host.key('Space', false) if line.n then task.wait(line.n) end end,
    twice = function(line)                      -- once more in the air
        alive() host.key('Space', true) task.wait(.1) host.key('Space', false)
        task.wait(.25)
        host.key('Space', true) task.wait(.1) host.key('Space', false)
    end,
    die = function() alive() host.kill() end,
    respawn = function() alive() host.kill() local c = me.Character local since = host.clock() repeat task.wait(.1) until me.Character ~= c and body() or host.clock() - since > 12 task.wait(.3) end,
    set = function(line) return host.give(line.stat, line.n) end,
    type = function(line, x) local b = find(x, 'TextBox')
        if not b then for _, y in gui:GetDescendants() do if y:IsA('TextBox') and onScreen(y) then b = y break end end end      -- the box that is open now
        if not b then return `{x.Name} is no box to type in` end host.write(b, line.text) return nil end,
    unequip = function() alive() human():UnequipTools() end,
    equip = function(line, x)
        alive()
        local tool = if x:IsA('Tool') then x else x:FindFirstAncestorWhichIsA('Tool')
        if not tool then return `{x.Name} is no Tool` end
        if tool.Parent ~= me.Character and tool.Parent ~= me:FindFirstChild('Backpack') then touch(tool:FindFirstChild('Handle') or tool) task.wait(.3) end
        human():EquipTool(tool)
        return nil
    end,
    swing = function()
        local tool = me.Character and me.Character:FindFirstChildOfClass('Tool')
        if not tool then return 'he holds no tool' end
        host.key('MouseButton1', true)
        host.swing(tool)
        task.wait(.05)
        host.key('MouseButton1', false)
        return nil
    end,
    attack = function(line, x)
        alive()
        if not me.Character:FindFirstChildOfClass('Tool') then
            local tool = me:FindFirstChild('Backpack') and me.Backpack:FindFirstChildOfClass('Tool')
            if not tool then return 'he has no tool to attack with' end
            human():EquipTool(tool)
            task.wait(.1)
        end
        put((beside(x, line.n or 2.5))) face(x) task.wait(.1)
        return acts.swing(line, x)
    end,
    beat = function(line, x)                    -- until it is gone, coming back after he died himself
        local since = host.clock()
        while there(x) and host.clock() - since < 90 do
            local bad = acts.attack({n = 1.5}, x)
            if bad then return bad end
            task.wait(.55)
        end
        return if there(x) then `{x.Name} was not beaten in 90 seconds` else nil
    end,
    under = function(line, x)
        local at = box(x)
        put(Vector3.new(at.X, 3.05, at.Z))
    end,
    friends = function(line, x) 
        local at = x and box(x)
        return host.friends(line.n, line.stat, at and Vector3.new(at.X, (ground(at, {me.Character}) or 0) + 3.1, at.Z))
    end,
    climb = function(line, x)                   -- walks against it, from the front or from behind
        local at, size = box(x)
        local side = if line.back then -1 else 1
        put(Vector3.new(at.X, 3.05, at.Z + side * (size.Z / 2 + 1.6)))
        for _ = 1, 25 do if human() then human():MoveTo(Vector3.new(at.X, 3, at.Z)) end task.wait(.1) end
    end,
    fall = function(line, x)
        alive()
        local at, size = nil, nil
        if x then at, size = box(x) end
        put(if at then Vector3.new(at.X, at.Y + size.Y / 2 + 5 + (line.n or 15), at.Z) else body().Position + Vector3.new(0, (line.n or 30) + 2, 0))
    end,
    look = function(line, x) alive() face(x) end,
}

local function ran()
    local list = {}
    for n in met do table.insert(list, n) end
    table.sort(list)
    if blocked then return '. ' .. blocked end
    return if #list > 0 then '. He ran into ' .. table.concat(list, ', ', 1, math.min(#list, 6)) else ''
end
local out = {}
task.wait(.6)                                   -- the scripts have begun
alive()
home = body() and body().Position or Vector3.new(0, 5, 0)
for _, line in demand do if line.who and line.who ~= 'me' and not other[line.who] then for _, x in all(line.who) do start(x) end end end
local i = 1
local function patient(line) return if line.op == 'stays' then 1 elseif line.wait then line.wait elseif line.op == 'is' or line.op == 'contains' then 3 else 6 end
while i <= #demand do
    local line = demand[i]
    local last = i
    while demand[last + 1] and (demand[last + 1].see or demand[last + 1].act == 'wait') do last += 1 end
    if line.see then last = i - 1 while demand[last + 1] and (demand[last + 1].see or demand[last + 1].act == 'wait') do last += 1 end end
    -- who is meant, then how it all is before he does it
    local x
    if line.act and line.name then
        x = nearest(line.name)
        if not x then
            table.insert(out, {n = i, ok = false, why = `there is no {line.name} to {line.act}`})
            break
        end
        chosen[line.name] = x
        start(x)
    end
    watch = {}
    if line.act and line.act ~= 'wait' then stepped = host.clock() end      -- a sound from before does not count any more
    for k = i, last do
        if demand[k].see then
            local s = demand[k]
            watch[k] = {line = s, base = read(s.who, s.what, chosen[s.who], s.other)}
        end
    end
    sampling = true
    local since = host.clock()
    if line.act then
        local bad = nil
        if line.act == 'wait' then host.sleep(line.n) else
            for n = 1, line.times or 1 do
                if n > 1 then
                    task.wait(.6)
                    if line.act == 'touch' or line.act == 'stand' then acts.leave() task.wait(.3) end
                end
                bad = acts[line.act](line, if x and not there(x) and line.name then nearest(line.name) else x)
                if bad then break end
            end
        end
        if bad then
            table.insert(out, {n = i, ok = false, why = bad})
            break
        end
        table.insert(out, {n = i, ok = true})
        i += 1
    end
    local stop, waited = false, false
    while i <= last do
        line = demand[i]
        if line.act then
            host.sleep(line.n)
            waited = true
            table.insert(out, {n = i, ok = true})
            i += 1
            continue
        end
        local w = watch[i]
        local limit, from = patient(line), host.clock()
        sample()
        local answer = check(w)
        -- true from the start, and nothing has happened yet: it has to stay true for a moment
        if line.soft and waited then answer = true end      -- "stays no" after a wait speaks of now
        local early = answer == true and not line.soft and line.op ~= 'grows' and line.op ~= 'shrinks' and not w.differs and demand[1].act
        while answer == nil or early do
            if host.clock() - from >= (if early then 1 else limit) then break end
            task.wait(.05)
            sample()
            answer = check(w)
            if early and answer ~= true then early = false end
        end
        if answer == nil then answer = line.op == 'stays' end
        table.insert(out, {n = i, ok = answer, why = if answer then nil else `it was {tell(w.base)}, then {tell(w.last)}` .. (if line.want ~= nil and not line.with then `, wanted: {if line.never then 'not ' elseif line.op == 'is' then '' else line.op .. ' '}{tell({line.want})}` else '') .. (if line.who ~= 'me' and not other[line.who] and #all(line.who) == 0 then `. Nothing is called {line.who}` else '') .. ran(), after = short(host.clock() - since)})
        if not answer then stop = true break end
        i += 1
    end
    if stop then break end
end
return out
