-- Plays the proof of a wish: a script that was written from his sentence alone, before there was any code. It follows the first part of
-- studiojudge.luau (how a player gets about, what a thing looks like) and keeps a log of what the world did, for a reader who sees nothing else.
-- `q.play` is the script, `q.soft` runs it to the end whatever fails (is it a script at all, and what is true before anything is built).
local first_, realKey, realLook = me, host.key, host.look
local say
host.key = function(name, down)
    if me == first_ then return realKey(name, down) end
    if name == 'Space' then if down and human() then human().Jump = true end return end
    say(`  ({me.Name} has no keyboard in this rehearsal, so nothing comes of that)`)
end
host.look = function(x) if me == first_ then realLook(x) end end

---------------------------------------------------------------------------------------------- sounds
local LASTS = {bass = 1, button = .6, clickfast = .3, collide = 1.2, electronicpingshort = .7, hit = .8, snap = .4, splat = .5, swoosh = .4, swordlunge = .8, swordslash = .7, switch = .2, unsheath = .7, victory = 1.3}
local heard_ = {}                               -- each time one began: the names it goes by, so a sound that is gone by now still counts
local function lasts(s) return (LASTS[string.lower(s.SoundId:match('([%w_]+)%.%w+$') or '')] or 1) / math.max(s.PlaybackSpeed, .05) end
local function sings(list)
    for _, s in list do
        if s.SoundId ~= '' and s.Volume > 0 and s.IsPlaying and (s.Looped or begun[s] and host.clock() - begun[s] < lasts(s)) then return true end
    end
    return false
end
local function heard(name)
    local want, n = plain(if typeof(name) == 'Instance' then name.Name else tostring(name)), 0
    for _, names in heard_ do if names[want] or names[(want:gsub('%d+$', ''))] then n += 1 end end
    return n
end

---------------------------------------------------------------------------------------------- the log
local log, began = {}, host.clock()
local function at_() return math.floor((host.clock() - began) * 10 + .5) / 10 end
local function n_(v) return tostring(math.floor(v * 10 + .5) / 10) end
local function v_(v) return `({n_(v.X)}, {n_(v.Y)}, {n_(v.Z)})` end
local function tint(c)
    local names, h, s, v = {}, c:ToHSV()
    for n in called(c) do table.insert(names, n) end
    table.sort(names)
    return if #names == 0 then 'coloured' else table.concat(names, '/')
end
function say(text, from) if #log < 900 then table.insert(log, {from or at_(), text, #log}) end end
local tops = {[workspace] = true, [gui] = true}
local title_
local function title(x) return title_(x) .. (if host.lone(x) then " (only on Player1's own screen)" else '') end
function title_(x)
    local up = x.Parent
    if x == gui or not up then return x.Name end
    local plr = players:GetPlayerFromCharacter(up) or up.Parent and players:GetPlayerFromCharacter(up.Parent)
    if plr then return `{x.Name} on {plr.Name}'s body` end
    local whose = x:FindFirstAncestorOfClass('Player')
    if whose and not x:IsDescendantOf(gui) then return `{whose.Name}'s {x.Name}` end
    if tops[up] or up:IsA('Folder') or up:IsA('ScreenGui') or up:IsA('Player') then return x.Name end
    return `{x.Name} in {up.Name}`
end
local EFFECT = {Trail = 'a trail', Beam = 'a beam', Fire = 'fire', Smoke = 'smoke', Sparkles = 'sparkles', ParticleEmitter = 'particles', Highlight = 'an outline glow', PointLight = 'a light', SpotLight = 'a light', SurfaceLight = 'a light'}
local LIMB = {}
local function limb(x) return players:GetPlayerFromCharacter(x.Parent) ~= nil and not x:IsA('Tool') end
local function look_(x)                         -- what can be seen or heard of it now: a few words each, compared from one moment to the next
    local f = {}
    if x:IsA('BasePart') then
        if limb(x) then
            f.color = tint(x.Color)
            if x.Name ~= 'HumanoidRootPart' then
                f.seen = x.Transparency < .95
                local r = x.Parent:FindFirstChild('HumanoidRootPart')
                if r and (x.Name:find('Hand') or x.Name:find('Foot') or x.Name == 'Head' or x.Name == 'UpperTorso') then f.turn = r.CFrame:ToObjectSpace(x.CFrame) end
            end
            return f
        end
        f.seen, f.solid = x.Transparency < .95, x.CanCollide
        f.pos, f.turn, f.size = x.Position, x.CFrame, x.Size
        if f.seen then f.color, f.material = tint(x.Color), x.Material.Name end
        if x.Material == Enum.Material.Neon and f.seen then f.glow = true end
    elseif x:IsA('GuiObject') then
        f.seen = onScreen(x) and (clear(x) < .9 or x.BackgroundTransparency < .9)
        if f.seen then
            f.pos = Vector3.new(x.AbsolutePosition.X, x.AbsolutePosition.Y, 0)
            f.wide = Vector3.new(x.AbsoluteSize.X, x.AbsoluteSize.Y, 0)
            if x.BackgroundTransparency < .9 then f.color = tint(x.BackgroundColor3) end
            if x:IsA('TextLabel') or x:IsA('TextButton') or x:IsA('TextBox') then f.text = (x.Text:gsub('<[^>]+>', '')) f.ink = tint(x.TextColor3) end
        end
    elseif EFFECT[x.ClassName] then
        if x:IsA('Trail') or x:IsA('Beam') then f.joined = x.Attachment0 ~= nil and x.Attachment1 ~= nil end
        f.on = x.Enabled and not (x:IsA('Light') and x.Brightness <= 0) and not (x:IsA('ParticleEmitter') and x.Rate <= 0)
        if f.on then
            if x:IsA('Light') then f.bright = x.Brightness f.color = tint(x.Color) end
            if x:IsA('ParticleEmitter') then f.rate = x.Rate end
            if x:IsA('Trail') or x:IsA('Beam') then f.color = tint(x.Color.Keypoints[1].Value) end
        elseif x:IsA('ParticleEmitter') then f.burst = (host.puffs(x) or 0) > 0 end
    elseif x:IsA('ProximityPrompt') then
        f.on, f.text = x.Enabled, x.ActionText
    elseif x:IsA('Sound') then
        f.volume = if x.IsPlaying then x.Volume else nil
        if x.Looped then f.sings = x.IsPlaying and x.SoundId ~= '' end
    elseif x:IsA('Humanoid') then
        f.health = x.Health
        f.speed = x.WalkSpeed
        if x.JumpHeight ~= 7.2 then f.jumpheight = x.JumpHeight end
    elseif x:IsA('ValueBase') then
        f.value = if typeof(x.Value) == 'Instance' then x.Value.Name else tostring(x.Value)
    elseif x:IsA('Explosion') then f.on = true
    elseif x:IsA('Tool') then f.on = true
    else return nil end
    return f
end
local WORD = {
    seen = function(a, b) return if b then 'becomes visible' else 'is no longer visible' end,
    solid = function(a, b) return if b then 'is solid again' else 'can be walked through' end,
    glow = function(a, b) return if b then 'glows (neon)' else 'stops glowing' end,
    on = function(a, b) return if b then 'switches on' else 'switches off' end,
    sings = function(a, b) return if b then 'plays over and over' else 'stops: silence' end,
    burst = function(a, b) return if b then 'throws a burst of particles' else nil end,
    joined = function(a, b) return if b then nil else 'draws nothing: its two attachments are missing' end,
    text = function(a, b) return `text: "{b or ''}"` end, value = function(a, b) return `value {a or 'none'} -> {b or 'none'}` end,
}
local MOVES = {pos = 'moves', size = 'changes size', wide = 'changes size', volume = 'volume', bright = 'brightness', rate = 'particle rate', health = 'health', speed = 'walk speed', turn = 'turns', jumpheight = 'jump height'}
local known, running_ = {}, {}
local function differ(a, b)
    if typeof(a) ~= typeof(b) then return true end
    if typeof(a) == 'Vector3' then return (a - b).Magnitude > .04 end
    if typeof(a) == 'CFrame' then return a.LookVector:Dot(b.LookVector) < .9997 or a.UpVector:Dot(b.UpVector) < .9997 end
    if typeof(a) == 'number' then return math.abs(a - b) > .02 end
    return a ~= b
end
local function tellof(k, v) return if v == nil then 'nothing' elseif typeof(v) == 'Vector3' then (if k == 'wide' then `{n_(v.X)} x {n_(v.Y)}` else v_(v)) elseif typeof(v) == 'number' then n_(v) else '' end
local function close_(e)                        -- one movement, from its beginning to its end, is one line
    if e.muted then say(`{e.name} stops {if e.k == 'turn' then 'turning' elseif e.k == 'pos' then 'moving' else 'changing'}`, e.last) return end
    local span = if e.last - e.from > .15 then ` (until {n_(e.last)} s)` else ''
    if (e.flips or 0) >= 2 and e.most < 12 and not e.name:find("'s place", 1, true) then
        if e.k == 'turn' then say(`{e.name} wobbles, turning to and fro {e.flips + 1} times{span}`, e.from) return end
        say(`{e.name} {if e.k == 'pos' then 'shakes to and fro' else 'changes size to and fro'}, {e.flips + 1} times, by up to {math.floor(e.most * 100 + .5) / 100}` .. (if differ(e.a, e.b) then `, and ends at {tellof(e.k, e.b)}` else ', and is back where it was') .. span, e.from)
    elseif e.k == 'turn' then
        local to = ''
        if e.x and e.x:IsA('BasePart') and not limb(e.x) then
            for _, p in players:GetPlayers() do
                local r = p.Character and p.Character:FindFirstChild('HumanoidRootPart')
                local way = r and (r.Position - e.x.Position) * Vector3.new(1, 0, 1)
                if way and way.Magnitude > .5 and way.Magnitude < 25 and way.Unit:Dot(e.x.CFrame.LookVector) > .94 then to = ', and now faces ' .. p.Name end
            end
        end
        say(`{e.name} turns{to}{span}`, e.from)
    else
        if not e.far and not differ(e.a, e.b) then return end
        local way = if e.far then `, on the way as far as {tellof(e.k, e.far)}` else ''
        say(`{e.name}: {MOVES[e.k]} {tellof(e.k, e.a)} -> {tellof(e.k, e.b)}{way}{span}`, e.from)
    end
end
local function describe(x, f)
    f = f or look_(x) or {}
    local bits = {x.ClassName}
    if f.pos and x:IsA('BasePart') then table.insert(bits, `at {v_(f.pos)} size {v_(select(2, box(x)) or f.size)}`) elseif f.pos then table.insert(bits, `on the screen at {n_(f.pos.X)}, {n_(f.pos.Y)}, {n_(f.wide.X)} x {n_(f.wide.Y)} of 1280 x 720`) end
    if f.color then table.insert(bits, f.color) end
    if f.material and f.material ~= 'SmoothPlastic' then table.insert(bits, f.material) end
    if f.text then table.insert(bits, `"{f.text}"`) end
    if f.seen == false then table.insert(bits, 'not visible') end
    if f.solid == false then table.insert(bits, 'can be walked through') end
    if f.on == false then table.insert(bits, 'off') elseif f.on then table.insert(bits, 'on') end
    if f.joined == false then table.insert(bits, 'draws nothing: it has not its two attachments') end
    if f.health then table.insert(bits, `health {n_(f.health)}`) end
    if f.value then table.insert(bits, 'value ' .. f.value) end
    if x:IsA('Sound') then table.insert(bits, (x.SoundId:match('[^/]+$') or 'no sound file') .. (if f.volume then ' playing' else ' silent')) end
    return table.concat(bits, ', ')
end
local function gather()
    local list = {}
    local function under_(top)
        for _, x in top:GetDescendants() do
            if x.Name ~= 'Baseplate' and not x:IsA('LuaSourceContainer') then list[x] = true end
        end
    end
    under_(workspace) under_(gui)
    for _, p in players:GetPlayers() do
        for _, x in p:GetDescendants() do if x:IsA('ValueBase') then list[x] = true end end
        local b = p:FindFirstChild('Backpack')
        if b then for _, x in b:GetChildren() do if x:IsA('Tool') then list[x] = true end end end
    end
    for _, x in game:GetService('SoundService'):GetDescendants() do list[x] = true end
    return list
end
local extra = {}
local function people()                         -- the players themselves, the camera, the sky, numbers kept as attributes
    local f = {}
    for _, p in players:GetPlayers() do
        local r = p.Character and p.Character:FindFirstChild('HumanoidRootPart')
        local h = p.Character and p.Character:FindFirstChildOfClass('Humanoid')
        f[p.Name .. "'s place"] = r and r.Position or nil
        f[p.Name .. ' is'] = if not h then 'without a body' elseif h.Health <= 0 then 'dead' elseif h.SeatPart then 'sitting' else 'alive'
        f[p.Name .. "'s team is"] = p.Team and p.Team.Name or nil
        for k, v in p:GetAttributes() do f[`{p.Name}'s {k} is`] = tostring(v) end
        if p.Character then for k, v in p.Character:GetAttributes() do f[`{p.Name}'s {k} is`] = tostring(v) end end
        local t = p.Character and p.Character:FindFirstChildOfClass('Tool')
        f[p.Name .. ' holds'] = if t then t.Name else 'nothing'
    end
    local c = workspace.CurrentCamera
    f['the camera is'] = if c.CameraType == Enum.CameraType.Custom then 'the usual one behind the player' else 'led by a script'
    f['the view angle is'] = n_(c.FieldOfView)
    if c.CameraType ~= Enum.CameraType.Custom then f["the camera's place"] = c.CFrame.Position end
    f['the camera shakes'] = if shakes > 3 then 'yes' else 'no'
    f['the time of day is'] = tostring(math.floor(lighting.ClockTime * 2) / 2)
    f['the fog ends at'], f['the sky light is'] = n_(lighting.FogEnd), n_(lighting.Brightness)
    return f
end
local function step_(key, name, k, a, b, x)
    local now_ = at_()
    if MOVES[k] and typeof(a) == typeof(b) and a ~= nil then
        local e = running_[key]
        if not e then e = {name = name, x = x, k = k, a = a, from = now_, last = now_} running_[key] = e end
        if typeof(b) ~= 'number' then            -- to and fro: a shake, a wobble, a bounce
            local function v(x) return if typeof(x) == 'CFrame' then x.LookVector + x.UpVector * 1.3 else x end
            local d = v(b) - v(e.b or e.a)
            if e.d and d:Dot(e.d) < 0 then e.flips = (e.flips or 0) + 1 end
            if d.Magnitude > .02 then e.d = d end
            e.most = math.max(e.most or 0, (v(b) - v(e.a)).Magnitude)
        end
        e.b, e.last = b, now_
        if typeof(b) == 'Vector3' then
            if not e.top or (b - e.a).Magnitude > e.top then e.top, e.high = (b - e.a).Magnitude, b end
        end
        if not e.muted and now_ - e.from > 4 then
            e.muted = true
            say(`{name} keeps {if k == 'turn' then 'turning' elseif k == 'pos' then 'moving' else 'changing its ' .. MOVES[k]}` .. (if e.high then `, so far {tellof(k, e.a)} -> {tellof(k, b)}` else ''), e.from)
        end
        return
    end
    local w = WORD[k]
    if w then
        local t = w(a, b)
        if t then say(`{name} {t}`) end
    elseif MOVES[k] then
        if b ~= nil and a == nil then return end
    else say(`{name}: {k} {tostring(a or 'none')} -> {tostring(b or 'none')}`) end
end
local lastLook, lost, gone_ = -1, {}, {}
local thrown = {}
local function record(firstTime)
    for _, p in players:GetPlayers() do         -- no legs do that: a jump leaves the ground at 50
        local r = p.Character and p.Character:FindFirstChild('HumanoidRootPart')
        local h = p.Character and p.Character:FindFirstChildOfClass('Humanoid')
        if not r or not h then continue end
        local v = r.AssemblyLinearVelocity
        local flat = Vector3.new(v.X, 0, v.Z).Magnitude
        local how = if v.Y > 54 and v.Y > (if h.UseJumpPower then h.JumpPower else math.sqrt(2 * workspace.Gravity * h.JumpHeight)) * 1.08 then 'up into the air' elseif flat > h.WalkSpeed * 1.5 + 12 then 'along' else nil
        local was = thrown[p]
        if how and (not was or was.how ~= how or host.clock() - was.at > .3) then say(`{p.Name} is thrown {how}, at {math.floor(v.Magnitude + .5)} studs a second`) end
        if how then thrown[p] = {how = how, at = host.clock()} end
    end
    if host.clock() - lastLook < .09 and not firstTime then return end
    lastLook = host.clock()
    local list = gather()
    for x in list do
        local f = look_(x)
        if not f then continue end
        local old = known[x]
        if not old then
            known[x] = f
            if not firstTime and not (x:IsA('BasePart') and limb(x)) and not (x:IsA('Humanoid') and players:GetPlayerFromCharacter(x.Parent)) then
                if f.seen ~= false and f.on ~= false then say(`{title(x)} appears: {describe(x, f)}`) end
            end
            continue
        end
        f.name_ = title(x)
        if f.pos and x:IsA('BasePart') and f.pos.Y < -60 and not lost[x.Name] then lost[x.Name] = true table.insert(gone_, x.Name) end
        if f.seen ~= old.seen then
            if f.seen and x:IsA('GuiObject') then say(`{f.name_} becomes visible: {describe(x, f)}`) else step_(x, f.name_, 'seen', old.seen, f.seen) end
        end
        if f.solid == false and old.solid then      -- the board gives way and the band on it does not: then nobody gets through
            for _, p in x:GetDescendants() do if p:IsA('BasePart') and p.CanCollide then say(`{f.name_} can be walked through, but {p.Name} on it is still solid`) f.half_ = true break end end
        end
        for k in WORD do if k ~= 'seen' and not (k == 'solid' and f.half_) and f[k] ~= old[k] and not (f.seen == false and k == 'text') then step_(x, f.name_, k, old[k], f[k]) end end
        for _, k in {'pos', 'turn', 'size', 'wide', 'volume', 'bright', 'rate', 'health', 'speed', 'jumpheight'} do
            if (f[k] ~= nil or old[k] ~= nil) and differ(old[k], f[k]) then step_(tostring(k) .. f.name_ .. tostring(x:GetDebugId()), f.name_, k, old[k], f[k], x) end
        end
        for _, k in {'color', 'ink', 'material'} do if f[k] ~= old[k] and f[k] and old[k] then say(`{f.name_} turns {if k == 'ink' then 'its writing ' else ''}{old[k]} -> {f[k]}`) end end
        known[x] = f
    end
    for x, f in known do
        if not list[x] then
            known[x] = nil
            if f.seen ~= false and f.on ~= false and not f.limb and not (x:IsA('BasePart') and f.pos == nil) and not x:IsA('Humanoid') then say(`{f.name_ or x.Name} is gone`) end
        end
    end
    local f = people()
    for k, v in f do
        if differ(extra[k], v) and not firstTime then
            if typeof(v) == 'Vector3' and typeof(extra[k]) == 'Vector3' then step_(k, k, 'pos', extra[k], v) else say(`{k} {if typeof(v) == 'Vector3' then v_(v) else v}`) end
        end
    end
    extra = f
    for key, e in running_ do
        if host.clock() - began - e.last > .35 then
            if e.high and (e.high - e.b).Magnitude > 1 then e.far = e.high end
            close_(e)
            running_[key] = nil
        end
    end
end

---------------------------------------------------------------------------------------------- what the script can say
local out, ended, soft = {}, false, q.soft
local results = {log = log, checks = out, fell = gone_}
local function halt() ended = true error('TP:halt', 0) end
local function miss(text) if soft then return nil end table.insert(out, {ok = false, text = text, why = text}) halt() end
local actor = {}
local function thing(name)
    if name == nil then return nil end
    if getmetatable(name) == actor then return name.player.Character end
    if typeof(name) == 'Instance' then return if name:IsDescendantOf(game) then name else nil end
    if type(name) ~= 'string' then error(`touch, near, seen, playing and the like need a name in quotes or an instance, not a {typeof(name)}`, 0) end
    return nearest(name)
end
local function as_(who, fn, ...)
    local was = me
    me = who
    local got = table.pack(pcall(fn, ...))
    me = was
    if not got[1] then error(got[2], 0) end
    return table.unpack(got, 2, got.n)
end
local function known_(x) return if getmetatable(x) == actor then x.player.Name elseif typeof(x) == 'Instance' then x.Name else tostring(x) end
actor.__index = function(self, k)
    if actor[k] then return actor[k] end
    if k == 'Character' or k == 'Name' or k == 'Team' or k == 'UserId' then return self.player[k] end
    if k == 'root' then return self.player.Character and self.player.Character:FindFirstChild('HumanoidRootPart') end
    if k == 'humanoid' then return self.player.Character and self.player.Character:FindFirstChildOfClass('Humanoid') end
    local ok, v = pcall(function() return self.player[k] end)
    if ok then return v end
    error(`a player has no verb or property "{tostring(k)}"`, 0)
end
local side_
local function verb(name, needs, word, fn)
    actor[name] = function(self, x, ...)
        if getmetatable(self) ~= actor then error(`write me:{name}(...) with a colon`, 0) end
        local args = table.pack(...)
        local target
        if name == 'walk' and typeof(x) == 'Vector3' then       -- on his own feet, through whatever lies between
            say(`> {self.player.Name} walks to {v_(x)}`)
            local function on() as_(self.player, function() alive() walk(x, 14, 1.2) end) end
            if self.player == first_ then on() else host.server(on) end
            task.wait(.05)
            return
        end
        if needs and typeof(x) == 'Vector3' and (name == 'touch' or name == 'near' or name == 'stand') then
            self:go(x)
            if name == 'stand' and args[1] then task.wait(args[1]) end
            return
        end
        if needs then
            target = thing(x)
            if not target then
                say(`> {self.player.Name} tries "{word(known_(x), ...)}", but there is no {known_(x)}`)
                return miss(`there is no {known_(x)} to {name}`)
            end
        end
        say('> ' .. self.player.Name .. ' ' .. word(if needs then known_(target) else x, ...))
        local bad
        local function go() bad = as_(self.player, fn, if needs then target else x, table.unpack(args, 1, args.n)) end
        if self.player == first_ then go() else host.server(function() task.wait() go() end) end
        task.wait(.05)
        record()
        if name == 'touch' or name == 'stand' or name == 'walk' then       -- what really was in his way or under his feet
            local list, own = {}, false
            for n, o in side_ or {} do if o.Parent and o.CanTouch and not met[n] then met[n] = o end end
            side_ = nil
            for n, o in met do if o.Parent and o.CanTouch then table.insert(list, n) if target and (o == target or o:IsDescendantOf(target)) then own = true end end end
            table.sort(list)
            if own and target:IsA('Model') then say(`  he touches: {table.concat(list, ', ', 1, math.min(#list, 6))}`)
            elseif target and target:IsA('PVInstance') and not own and target.Parent and not target:IsDescendantOf(self.player.Character) then say(`  he does not get to {known_(target)} itself, he runs into: {if #list > 0 then table.concat(list, ', ', 1, math.min(#list, 5)) else 'nothing'}`) end
        end
        if type(bad) == 'string' then
            say('  that did not work: ' .. bad)
            return miss(bad)
        end
    end
end
verb('touch', true, function(x) return 'walks into or onto ' .. x end, function(x)
    local at, size = box(x)
    if at and fact.solid(x) and size.Y >= 1.5 and size.Y < 8 and not x:FindFirstChildWhichIsA('Humanoid', true) then      -- from where he comes, against its side, before he hops on
        local spot, way = beside(x, 2.2)
        put(spot) table.clear(met) task.wait(.05)
        local since, own = host.clock(), false
        while human() and host.clock() - since < .5 and not own do
            human():MoveTo(Vector3.new(at.X, spot.Y, at.Z)) task.wait(.05)
            for _, o in met do if o == x or o:IsDescendantOf(x) then own = true end end
        end
        if own then if human() and body() then human():MoveTo(body().Position) end side_ = table.clone(met) end
    end
    return touch(x)
end)
verb('stand', true, function(x, n) return `stands on or in {x}` .. (if n then ` for {n} s` else '') end, function(x, n) local bad = touch(x, true) if n then task.wait(n) end return bad end)
verb('near', true, function(x, n) return `goes near {x} ({n or 4} studs from its edge)` end, function(x, n) local at = beside(x, n or 4) put(at) face(x) task.wait(.1) end)
verb('walk', true, function(x) return 'walks to ' .. x end, function(x) return acts.walk({}, x) end)
verb('use', true, function(x) return `uses {x} (its prompt, click or button)` end, function(x)
    if me ~= first_ then
        local prompt, click = find(x, 'ProximityPrompt'), find(x, 'ClickDetector')
        if not prompt and not click then return `{x.Name} has no ProximityPrompt or ClickDetector, and {me.Name} has no screen here` end
        put((beside(if prompt and prompt.Parent:IsA('BasePart') then prompt.Parent else x, 3)))
        task.wait(.15)
        if prompt then if not prompt.Enabled then return `the prompt of {x.Name} is off` end host.prompt(prompt, me) else host.click(click, x, me) end
        task.wait(.1)
        return nil
    end
    return acts.use({}, x)
end)
verb('sit', true, function(x) return 'sits down on ' .. x end, function(x)
    local seat = if x:IsA('Seat') or x:IsA('VehicleSeat') then x else x:FindFirstChildWhichIsA('VehicleSeat', true) or x:FindFirstChildWhichIsA('Seat', true)
    if not seat then return `{x.Name} has no seat` end
    put(seat.Position + Vector3.new(0, 3.4, 0)) task.wait(.5)
end)
verb('climb', true, function(x, n) return `climbs {x} for {n or 2.5} s` end, function(x, n)
    local at, size = box(x)
    put(Vector3.new(at.X, math.max(at.Y - size.Y / 2, 0) + 3.05, at.Z + size.Z / 2 + 1.6))
    for _ = 1, (n or 2.5) * 10 do if human() then human():MoveTo(Vector3.new(at.X, 3, at.Z)) end task.wait(.1) end
end)
verb('leave', false, function() return 'goes far away' end, function() acts.leave() task.wait(.1) end)
verb('run', false, function(n) return `runs {n or 15} studs straight on, towards -z` end, function(n) alive() walk(body().Position - Vector3.new(0, 0, n or 15), (n or 15) / 8 + 2, .8) end)
verb('go', false, function(at) return if typeof(at) == 'Vector3' then `goes to {v_(at)}` else 'goes there' end, function(at)
    if typeof(at) ~= 'Vector3' then error('me:go(position) needs a Vector3', 0) end
    local floor = ground(at + Vector3.new(0, 1, 0))
    if floor and at.Y < floor + 3.05 and at.Y > floor - 4 then at = Vector3.new(at.X, floor + 3.05, at.Z) end
    put(at) task.wait(.1)
end)
local KEY_ = {}
local function keyed(name) return KEY_[string.lower(tostring(name):gsub('Enum%.KeyCode%.', ''))] or tostring(name):gsub('Enum%.KeyCode%.', '') end
KEY_ = {shift = 'LeftShift', ctrl = 'LeftControl', control = 'LeftControl', space = 'Space', enter = 'Return', click = 'MouseButton1', mouse = 'MouseButton1', ['1'] = 'One', ['2'] = 'Two', ['3'] = 'Three', ['4'] = 'Four', ['5'] = 'Five', ['6'] = 'Six', ['7'] = 'Seven', ['8'] = 'Eight', ['9'] = 'Nine', ['0'] = 'Zero'}
for i = 97, 122 do KEY_[string.char(i)] = string.upper(string.char(i)) end
verb('press', false, function(k, n) return `presses {k}` .. (if n then ` for {n} s` else '') end, function(k, n) alive() host.key(keyed(k), true) task.wait(n or .12) host.key(keyed(k), false) end)
verb('hold', false, function(k) return `holds {k} down` end, function(k) alive() host.key(keyed(k), true) end)
verb('release', false, function(k) return `lets go of {k}` end, function(k) host.key(keyed(k), false) end)
verb('jump', false, function() return 'jumps' end, function() alive() host.key('Space', true) task.wait(.1) host.key('Space', false) end)
verb('doubleJump', false, function() return 'jumps, and once more in the air' end, function() acts.twice() end)
verb('fall', false, function(n) return `falls from {n or 30} studs up` end, function(n) acts.fall({n = n}) end)
verb('die', false, function() return 'dies' end, function() alive() host.kill(me) task.wait(.1) end)
verb('respawn', false, function() return 'waits until he is back' end, function()
    local since = host.clock()
    while not (body() and human() and human().Health > 0) and host.clock() - since < 25 do task.wait(.1) end
    task.wait(.3)
    if not body() then return 'he did not come back' end
end)
verb('equip', true, function(x) return 'takes ' .. x .. ' in his hand' end, function(x) return acts.equip({}, x) end)
verb('unequip', false, function() return 'puts the tool away' end, function() alive() human():UnequipTools() end)
verb('swing', false, function() return 'swings the tool in his hand' end, function()
    if me ~= first_ then local t = me.Character and me.Character:FindFirstChildOfClass('Tool') if not t then return 'he holds no tool' end host.swing(t) return end
    return acts.swing()
end)
verb('attack', true, function(x) return `attacks {x} with his tool` end, function(x)
    if me ~= first_ then
        alive()
        local t = me.Character:FindFirstChildOfClass('Tool') or me.Backpack:FindFirstChildOfClass('Tool')
        if not t then return 'he has no tool to attack with' end
        human():EquipTool(t) put((beside(x, 2.5))) task.wait(.1) host.swing(t) return
    end
    return acts.attack({}, x)
end)
verb('type', true, function(x, text) return `types "{text}" into {x}` end, function(x, text) return acts.type({text = tostring(text)}, x) end)
verb('give', false, function(name, n) return `is given {name} = {n} by the tester` end, function(name, n) return host.give(name, n, me) end)
verb('health', false, function(n) return `is set to {n} health by the tester` end, function(n) human().Health = n end)
verb('quit', false, function() return 'leaves the game' end, function() if me == first_ then return 'only Player2 can leave the game' end host.quit(me) end)
local actorHealth = actor.health
actor.health = function(self, n) if n == nil then return as_(self.player, function() return mine.health() end) end if self.player == first_ then say(`> {self.player.Name} is set to {n} health by the tester`) host.give('health', n) task.wait(.05) return end return actorHealth(self, n) end
actor.stat = function(self, name) return as_(self.player, function() return stat(tostring(name)) end) end
actor.place = function(self) return as_(self.player, function() return body() and body().Position end) end
actor.speed = function(self) return as_(self.player, mine.speed) end
actor.feet = function(self) return as_(self.player, mine.y) end
actor.velocity = function(self) return as_(self.player, mine.velocity) end
actor.held = function(self) return as_(self.player, mine.held) end
actor.has = function(self, name) return as_(self.player, function() return plain(mine.tools()):find(plain(name), 1, true) ~= nil end) end
actor.dead = function(self) return as_(self.player, mine.dead) end
actor.sitting = function(self) return as_(self.player, mine.sitting) end
actor.sparks = function(self) return as_(self.player, mine.sparks) end
local function person(p) return setmetatable({player = p}, actor) end

local function plainly(x, fallback, fn)          -- a reading of something that is not there is "no", never an error
    local got = if type(x) == 'table' and getmetatable(x) == actor then x.player.Character else thing(x)
    if not got then return fallback end
    return fn(got)
end
local function spot(x)
    if typeof(x) == 'Vector3' then return x end
    if typeof(x) == 'CFrame' then return x.Position end
    if x == workspace.CurrentCamera then return x.CFrame.Position end
    if x == nil then return nil end
    return plainly(x, nil, function(y) if y:IsA('Model') and players:GetPlayerFromCharacter(y) then local r = y:FindFirstChild('HumanoidRootPart') return r and r.Position end return (box(y)) end)
end
local friends_ = 0
local play = {
    me = person(first_), wait = task.wait,
    join = function()
        friends_ += 1
        local p = host.second(friends_)
        say(`> {p.Name} comes into the game`)
        task.wait(.4)
        return person(p)
    end,
    thing = thing, things = function(name) return if typeof(name) == 'Instance' then {name} else all(name) end,
    count = function(name) local n = 0 for _, x in all(name) do if there(x) then n += 1 end end return n end,
    seen = function(x) return plainly(x, false, there) end,
    text = function(x) return plainly(x, '', words) end, screen = screen,
    lit = function(x) return plainly(x, false, glows) end, sparks = function(x) return plainly(x, false, sparks) end,
    heard = heard,
    playing = function(x)
        if x ~= nil then return plainly(x, false, function(y) return sings(sounds(y)) end) end
        for _, top in PLACES do if sings(sounds(top)) then return true end end
        return me.Character ~= nil and sings(sounds(me.Character))
    end,
    solid = function(x) return plainly(x, false, function(y) return there(y) and fact.solid(y) end) end, open = function(x) return plainly(x, false, open) end,
    color = function(x, name) return plainly(x, false, function(y) for _, c in paints(y) do if called(c)[string.lower((tostring(name):gsub('gray', 'grey')))] then return true end end return false end) end,
    pos = spot, size = function(x) return plainly(x, nil, function(y) if y:IsA('GuiObject') then return Vector3.new(y.AbsoluteSize.X, y.AbsoluteSize.Y, 0) end return (select(2, box(y))) end) end,
    dist = function(a, b) local p, r = spot(a), spot(b) return if p and r then (p - r).Magnitude else math.huge end,
    clear = function(x) return plainly(x, 1, function(y) return if y:IsA('GuiObject') then clear(y) else fact.transparency(y) or 1 end) end,
    turn = function(x) return plainly(x, nil, function(y) local p = partsOf(y)[1] return p and p.CFrame end) end,
    hp = function(x) return plainly(x, nil, fact.health) end,
    shaking = function() return shakes > 3 end,
    camera = workspace.CurrentCamera, lighting = lighting, v3 = Vector3.new,
}
local trace                                     -- what each reading said while a check looked, for the one who has to find the fault
local function shownv(v)
    if typeof(v) == 'number' then return n_(v) elseif typeof(v) == 'Vector3' then return v_(v) elseif typeof(v) == 'string' then return `"{v:sub(1, 80)}"` elseif typeof(v) == 'CFrame' then return 'a CFrame' elseif typeof(v) == 'table' then return #v .. ' things' end
    return tostring(v)
end
local function traced(name, fn, own)
    return function(...)
        local got = fn(...)
        if trace then
            local args = {}
            for i, a in {...} do if own and i == 1 then continue end table.insert(args, if typeof(a) == 'string' then `"{a}"` elseif typeof(a) == 'Instance' then a.Name elseif getmetatable(a) == actor then a.player.Name else shownv(a)) end
            trace[`{name}({table.concat(args, ', ')})`] = shownv(got)
        end
        return got
    end
end
for _, k in {'count', 'seen', 'text', 'screen', 'lit', 'sparks', 'playing', 'heard', 'solid', 'open', 'color', 'pos', 'size', 'dist', 'clear', 'hp', 'shaking'} do play[k] = traced(k, play[k]) end
for _, k in {'health', 'stat', 'place', 'speed', 'feet', 'velocity', 'held', 'has', 'dead', 'sitting', 'sparks'} do actor[k] = traced('player:' .. k, actor[k], true) end
local function readings()
    local list = {}
    for k, v in trace or {} do table.insert(list, `{k} = {v}`) end
    table.sort(list)
    return if #list > 0 then '. Read at that moment: ' .. table.concat(list, '; ', 1, math.min(#list, 8)) else ''
end
local function truth(fn)
    trace = {}
    local ok, v = pcall(fn)
    if ok then return v and true or false, if type(v) == 'string' then v else nil end
    v = tostring(v)
    if v:find('TP:halt', 1, true) then error(v, 0) end
    return false, v:gsub('^[^:]*:%d+: ', '')
end
local function condition(a, b, c, name)
    if type(a) ~= 'string' or type(b) ~= 'function' then error(`{name}("what is seen, in words", function() return ... end, seconds)`, 0) end
    return a, b, tonumber(c)
end
function play.must(text, fn, within)
    text, fn, within = condition(text, fn, within, 'must')
    local since, ok, why = host.clock(), nil, nil
    repeat
        ok, why = truth(fn)
        if ok then break end
        task.wait(.05)
    until host.clock() - since > (within or 3)
    table.insert(out, {ok = ok, text = text, kind = 'must', at = at_(), why = if ok then nil else (why or `it did not come true within {within or 3} s`) .. readings()})
    if not ok and not soft then halt() end
end
function play.stays(text, fn, seconds)
    text, fn, seconds = condition(text, fn, seconds, 'stays')
    local since, ok, why = host.clock(), nil, nil
    repeat
        ok, why = truth(fn)
        if not ok then break end
        task.wait(.05)
    until host.clock() - since > (seconds or 1)
    table.insert(out, {ok = ok, text = text, kind = 'stays', at = at_(), why = if ok then nil else (why or `it was not true {n_(host.clock() - since)} s after this check began`) .. readings()})
    if not ok and not soft then halt() end
end
function play.watch(fn)                         -- a flash, a puff: did it happen at any time from now on
    if type(fn) ~= 'function' then error('watch(function() return ... end)', 0) end
    local hit = false
    task.spawn(function() while not ended and not hit do if truth(fn) then hit = true end task.wait(.03) end end)
    return function() return hit end
end

local fn, bad = host.compile(q.play, play)
if not fn then return {checks = {{ok = false, broken = true, text = 'the play script', why = tostring(bad)}}, log = {}} end
host.keep(results)
task.wait(.6)                                   -- the scripts have begun
alive()
home = body() and body().Position or Vector3.new(0, 5, 0)
began = host.clock()
record(true)
local scene, lines_ = {}, {}
for x, f in known do
    if f.limb or x:IsA('Humanoid') and players:GetPlayerFromCharacter(x.Parent) or x:IsA('BasePart') and f.pos == nil then continue end
    f.name_ = title(x)
    if x:IsA('BasePart') or x:IsA('GuiObject') then start(x) end
    if x:IsA('Sound') and not f.volume or x:IsA('SpawnLocation') and x.Parent == workspace and x.Name == 'SpawnLocation' then continue end
    table.insert(scene, {title(x), describe(x, f)})
end
results.scene = scene
if q.life then                                   -- the same play in his second life, or only later: what worked must still work
    if q.life == 'second' then
        local p2 = play.join()
        play.me:die()
        play.me:respawn()
        p2:quit()
    else task.wait(q.life) end
    play.me:go(home)
    table.clear(out)
end
local recording = run.Heartbeat:Connect(function() record() end)
local function listen(s)
    if not s:IsA('Sound') then return end
    s.Played:Connect(function()
        local names, up = {}, s
        while up and up ~= game do names[plain(up.Name)] = true names[(plain(up.Name):gsub('%d+$', ''))] = true up = up.Parent end
        if s.SoundId ~= '' and s.Volume > 0 then table.insert(heard_, names) end
        say(`{title(s)} is heard: {s.SoundId:match('[^/]+$') or 'no sound file, so nothing'}{if s.Looped then ', over and over until it is stopped' else `, for about {n_(lasts(s))} s and then it is over`}, volume {n_(s.Volume)}`)
    end)
end
for _, x in game:GetDescendants() do listen(x) end
game.DescendantAdded:Connect(listen)
local ok, why = xpcall(fn, function(e)
    local n, rows = host.line(), string.split(q.play, '\n')
    e = tostring(e):gsub('^play:%d+: ', '')
    return if n and rows[n] then `{e}, in line {n}: {rows[n]:gsub('^%s+', ''):gsub(' __step%(%);', '')}` else e
end)
if not ok and not tostring(why):find('TP:halt', 1, true) then table.insert(out, {ok = false, broken = true, text = 'the play script', why = tostring(why)}) end
task.wait(.5)
record()
for _, e in running_ do close_(e) end
recording:Disconnect()
ended = true
table.sort(log, function(a, b) return if a[1] == b[1] then a[3] < b[3] else a[1] < b[1] end)
return results
