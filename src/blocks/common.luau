=== build
-- Only for making the parts. Nothing of this section stays in the place as a script.
local INK, STONE, WOOD, CREAM = rgb(38, 44, 58), rgb(96, 104, 122), rgb(122, 82, 52), rgb(250, 248, 242)
local function part(name, size, at, color, material, more)
    local p = make("Part", block, {Name = name, Size = size, Position = at, Color = color, Material = material or "SmoothPlastic"})
    for key, value in more or {} do p[key] = value end
    return p
end
local function ghost(name, size, at)                -- only feels, is never seen
    return part(name, size, at, CREAM, nil, {Transparency = 1, CanCollide = false, CanQuery = false, CastShadow = false})
end
local function caption(on, text, height, name)
    local sign = make("BillboardGui", on, {Name = name or "Label", Size = UDim2.fromOffset(200, 40), StudsOffsetWorldSpace = v3(0, height, 0), MaxDistance = 90})
    local line = make("TextLabel", sign, {Name = "Line", Size = UDim2.fromScale(1, 1), BackgroundColor3 = INK, BackgroundTransparency = .2, TextColor3 = CREAM, Font = "GothamBold", TextScaled = true, TextWrapped = true, Text = text})
    make("UITextSizeConstraint", line, {MaxTextSize = 20})
    make("UICorner", line, {CornerRadius = UDim.new(0, 8)})
    return line
end
local function screenLabel(name, at, anchor, size, text)
    local gui = make("ScreenGui", game.StarterGui, {Name = name .. "Gui", ResetOnSpawn = false})
    local line = make("TextLabel", gui, {Name = name, Position = at, AnchorPoint = anchor, Size = size, BackgroundColor3 = INK, BackgroundTransparency = .2, TextColor3 = CREAM, Font = "GothamBold", TextScaled = true, Text = text})
    make("UITextSizeConstraint", line, {MaxTextSize = 26})
    make("UIPadding", line, {PaddingLeft = UDim.new(0, 12), PaddingRight = UDim.new(0, 12), PaddingTop = UDim.new(0, 6), PaddingBottom = UDim.new(0, 6)})
    make("UICorner", line, {CornerRadius = UDim.new(0, 12)})
    return line, gui
end
local function prompt(on, action, thing, hold)
    return make("ProximityPrompt", on, {Name = "Prompt", ActionText = action, ObjectText = thing or "", HoldDuration = hold or 0, RequiresLineOfSight = false, MaxActivationDistance = 12, KeyboardKeyCode = "E", GamepadKeyCode = "ButtonX", ClickablePrompt = true})
end
local PUFFS = {
    sparkles = {"sparkles_main", rgb(255, 236, 150), 1}, confetti = {"sparkles_main", rgb(255, 120, 190), 1.4}, smoke = {"smoke_main", rgb(150, 154, 164), 2}, dust = {"smoke_main", rgb(206, 186, 150), 1.2},
    steam = {"smoke_main", rgb(240, 244, 250), 1.4}, splash = {"smoke_main", rgb(120, 190, 255), .9}, fire = {"fire_main", rgb(255, 150, 50), 1.2}, bubbles = {"sparkles_main", rgb(150, 220, 255), .7}, leaves = {"sparkles_main", rgb(120, 190, 80), .9}, embers = {"sparkles_main", rgb(255, 110, 30), .6},
}
local function puffs(on, name, kind, rate)
    local look = PUFFS[kind]
    return make("ParticleEmitter", on, {Name = name, Texture = `rbxasset://textures/particles/{look[1]}.dds`, Color = ColorSequence.new(look[2]), Size = NumberSequence.new(look[3], 0), Transparency = NumberSequence.new(.15, 1),
        Lifetime = NumberRange.new(.8, 1.6), Speed = NumberRange.new(3, 7), SpreadAngle = v2(60, 60), Rate = rate, Enabled = rate > 0})
end
-- A figure that a script moves. Its feet stand at 0, 0, 0 and it looks towards the player
local function figure(name, scale, skin, shirt, legs)
    local body = make("Model", block, {Name = name})
    local function limb(what, size, x, y, color)
        return make("Part", body, {Name = what, Size = size * scale, CFrame = cf(0, 3 * scale, 0) * CFrame.Angles(0, math.pi, 0) * cf(x * scale, y * scale, 0), Color = color, Anchored = what == "HumanoidRootPart", CanCollide = false, Transparency = if what == "HumanoidRootPart" then 1 else 0})
    end
    local root_, torso, head = limb("HumanoidRootPart", v3(2, 2, 1), 0, 0, skin), limb("Torso", v3(2, 2, 1), 0, 0, shirt), limb("Head", v3(1.3, 1.3, 1.3), 0, 1.65, skin)
    make("Decal", head, {Name = "face", Texture = "rbxasset://textures/face.png", Face = "Front"})
    local function joint(what, a, b)
        local m = make("Motor6D", a, {Name = what, C0 = a.CFrame:ToObjectSpace(b.CFrame)})
        m.Part0, m.Part1 = a, b
    end
    joint("RootJoint", root_, torso)
    joint("Neck", torso, head)
    for _, l in {{"Left Arm", -1.5, 0, shirt, "Left Shoulder"}, {"Right Arm", 1.5, 0, shirt, "Right Shoulder"}, {"Left Leg", -.5, -2, legs, "Left Hip"}, {"Right Leg", .5, -2, legs, "Right Hip"}} do
        joint(l[5], torso, limb(l[1], v3(.98, 2, .98), l[2], l[3], l[4]))
    end
    body.PrimaryPart = root_
    return body, root_, head
end
local function noise(on)
    if SOUND == "none" then return end
    for i, name in if SOUND == "chime" then {"Sound", "High", "Highest"} else {"Sound"} do
        make("Sound", on, {Name = name, SoundId = SOUND_FILE, PlaybackSpeed = SOUND_SPEED * ({1, 1.27, 1.5})[i], Volume = .7, RollOffMaxDistance = 90})
    end
end
local function finish(heart, mover)                 -- what every block can have, then to its place
    if LABEL ~= "" then caption(heart, LABEL, heart.Size.Y / 2 + 2.5) end
    if GLOW then
        make("PointLight", heart, {Name = "Glow", Color = COLOR, Range = 14, Brightness = 2})
    end
    if AURA ~= "none" then puffs(heart, "Aura", AURA, 12) end
    noise(heart)
    if BURST ~= "none" then puffs(heart, "Burst", BURST, 0) end
    if MOTION ~= "none" then (mover or block):SetAttribute("Motion", MOTION) end
    block.WorldPivot = cf(0, 0, 0)
    if SIZE ~= 1 then block:ScaleTo(SIZE) end
    block:PivotTo(cf(AT_X, AT_Y, AT_Z) * CFrame.Angles(0, math.rad(AT_TURN), 0))
    block.PrimaryPart = heart
end
=== player
local Players = game:GetService("Players")
-- The living player whose body this part belongs to
local function playerOf(part)
    local body = part.Parent
    local human = body and body:FindFirstChildOfClass("Humanoid")
    if human and human.Health > 0 then return Players:GetPlayerFromCharacter(body) end
    return nil
end
=== rootof
-- The middle of a player's body, while he is alive
local function rootOf(player)
    local body = player.Character
    local human = body and body:FindFirstChildOfClass("Humanoid")
    return if human and human.Health > 0 then body:FindFirstChild("HumanoidRootPart") else nil
end
=== gap
-- How many studs a player is away from the edge of a part. A touch alone is never believed
local function gap(player, part)
    local root = rootOf(player)
    if not root then return math.huge end
    local at, half = part.CFrame:PointToObjectSpace(root.Position), part.Size / 2
    return Vector3.new(math.max(0, math.abs(at.X) - half.X), math.max(0, math.abs(at.Y) - half.Y), math.max(0, math.abs(at.Z) - half.Z)).Magnitude
end
=== tell
local shared = game:GetService("ReplicatedStorage"):WaitForChild("@BUILD@")
local function tell(player, text) shared.Screen:FireClient(player, "say", text) end
=== pay
-- Has he got what it costs? Numbers are attributes on the player: player:GetAttribute("Coins")
local warned = {}
local function pay(player)
    local have = player:GetAttribute(NEEDS) or 0
    if have < AMOUNT then
        if time() > (warned[player] or 0) then
            warned[player] = time() + 3
            tell(player, `You need {AMOUNT} {NEEDS}`)
        end
        return false
    end
    if TAKES then player:SetAttribute(NEEDS, have - AMOUNT) end
    return true
end
Players.PlayerRemoving:Connect(function(player) warned[player] = nil end)
=== happened
-- What everybody notices when it happens. Did tells the other parts of the game
local function happened(player)
    --if gives
    if player then player:SetAttribute(GIVES, (player:GetAttribute(GIVES) or 0) + WORTH) end
    --end
    --if sound
    heart.Sound:Play()
    --if sound=chime
    task.delay(.09, function() heart.High:Play() end)
    task.delay(.18, function() heart.Highest:Play() end)
    --end
    --end
    --if burst
    heart.Burst:Emit(24)
    --end
    --if shake
    shared.Screen:FireAllClients("shake", .6)
    --end
    --if message
    if player then tell(player, MESSAGE) else shared.Screen:FireAllClients("say", MESSAGE) end
    --end
    block:SetAttribute("Times", (block:GetAttribute("Times") or 0) + 1)
    block.Did:Fire(player)
end
=== numbers
-- Numbers. What a player owns is a number on him, an attribute: Coins, Keys, Apples.
-- Any script on the server can change it: player:SetAttribute("Coins", 5).
-- If leaderstats has a value of the same name, the two always stay the same.
local Players = game:GetService("Players")
local NUMBERS = @NUMBERS@
local function link(player, value)
    local name = value.Name
    if not value:IsA("ValueBase") or not value:FindFirstAncestor("leaderstats") or not table.find(NUMBERS, name) then return end
    if value.Value ~= 0 then player:SetAttribute(name, value.Value) else value.Value = player:GetAttribute(name) end
    value.Changed:Connect(function(n) player:SetAttribute(name, n) end)
    player:GetAttributeChangedSignal(name):Connect(function() value.Value = player:GetAttribute(name) end)
end
local function join(player)
    for _, name in NUMBERS do
        if player:GetAttribute(name) == nil then player:SetAttribute(name, 0) end
    end
    player.DescendantAdded:Connect(function(value) link(player, value) end)
    for _, value in player:GetDescendants() do link(player, value) end
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
=== screen
-- Screen. Short messages, a shaking camera and fading to black. The server says when:
-- shared.Screen:FireClient(player, "say", "Hello"), "shake", 0.6 or "fade", 1
local shared = game:GetService("ReplicatedStorage"):WaitForChild("@BUILD@")
local player = game:GetService("Players").LocalPlayer
local gui = player:WaitForChild("PlayerGui"):WaitForChild("ScreenGui")
local line, black = gui:WaitForChild("Message"), gui:WaitForChild("Black")
local TweenService = game:GetService("TweenService")
local turn = 0
local function say(text)
    turn += 1
    local mine = turn
    line.Text = text
    line.Visible = true
    task.delay(3.5, function() if mine == turn then line.Visible = false end end)
end
local function shake(seconds)
    local human = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
    if not human then return end
    local stop = time() + seconds
    while time() < stop do
        human.CameraOffset = Vector3.new(math.random() - .5, math.random() - .5, math.random() - .5) * .8
        task.wait()
    end
    human.CameraOffset = Vector3.zero
end
local function fade(seconds)
    black.BackgroundTransparency = 1
    black.Visible = true
    TweenService:Create(black, TweenInfo.new(seconds), {BackgroundTransparency = 0}):Play()
    task.wait(seconds + .3)
    TweenService:Create(black, TweenInfo.new(seconds), {BackgroundTransparency = 1}):Play()
    task.wait(seconds)
    black.Visible = false
end
shared:WaitForChild("Screen").OnClientEvent:Connect(function(what, value)
    if what == "say" then say(value) elseif what == "shake" then shake(value) elseif what == "fade" then fade(value) end
end)
=== screenbuild
do
    make("RemoteEvent", shared, {Name = "Screen"})
    local gui = make("ScreenGui", game.StarterGui, {Name = "ScreenGui", ResetOnSpawn = false, DisplayOrder = 20})
    make("Frame", gui, {Name = "Black", Position = UDim2.fromScale(-.5, -.5), Size = UDim2.fromScale(2, 2), BackgroundColor3 = rgb(0, 0, 0), Visible = false})
    local line = make("TextLabel", gui, {Name = "Message", AnchorPoint = v2(.5, 0), Position = UDim2.fromScale(.5, .2), Size = UDim2.fromScale(.6, .08), BackgroundColor3 = rgb(38, 44, 58), BackgroundTransparency = .15, TextColor3 = rgb(250, 248, 242), Font = "GothamBold", TextScaled = true, Text = "", Visible = false})
    make("UITextSizeConstraint", line, {MaxTextSize = 28})
    make("UIPadding", line, {PaddingLeft = UDim.new(0, 14), PaddingRight = UDim.new(0, 14), PaddingTop = UDim.new(0, 6), PaddingBottom = UDim.new(0, 6)})
    make("UICorner", line, {CornerRadius = UDim.new(0, 12)})
end
=== motion
-- Motion. Everything in this build that has an attribute Motion moves a little: spin, bob, sway, wobble, wave, flap, drift or pulse.
-- Give another part of the build that attribute and it moves too. Only for the eyes: on the server it all stays where it is.
local build = workspace:WaitForChild("@BUILD@")
local moving = {}
local WAYS = {
    spin = function(t) return CFrame.Angles(0, t * 2, 0) end,
    bob = function(t) return CFrame.new(0, .5 + math.sin(t * 3) * .5, 0) end,
    sway = function(t) return CFrame.Angles(0, 0, math.sin(t * 1.5) * .14) end,
    wobble = function(t) return CFrame.Angles(math.sin(t * 7) * .06, 0, math.cos(t * 6) * .06) end,
    roll = function(t) return CFrame.Angles(0, 0, t) end,
    wave = function(t) return CFrame.Angles(0, math.sin(t * 5) * .35, 0) end,
    drift = function(t) return CFrame.new(math.sin(t * .2) * 16, 0, 0) end,
    flap = function(t) return CFrame.new(math.sin(t * .7) * 5, math.sin(t * 5) * .4, math.cos(t * .9) * 4) * CFrame.Angles(0, t, 0) end,
}
local function add(thing)
    if thing:GetAttribute("Motion") and not moving[thing] then moving[thing] = {home = thing:GetPivot(), size = thing:IsA("BasePart") and thing.Size} end
end
local function watch(thing)
    if not thing:IsA("PVInstance") then return end
    add(thing)
    thing:GetAttributeChangedSignal("Motion"):Connect(function() add(thing) end)
end
for _, thing in build:GetDescendants() do watch(thing) end
build.DescendantAdded:Connect(watch)
game:GetService("RunService").Heartbeat:Connect(function()
    for thing, was in moving do
        local way = thing:GetAttribute("Motion")
        if not thing.Parent then moving[thing] = nil
        elseif way == "pulse" then
            local much = 1 + math.sin(time() * 4) * .12
            if was.size then thing.Size = was.size * much else
                for _, p in thing:GetChildren() do
                    if p:IsA("BasePart") then
                        if not p:GetAttribute("Wide") then p:SetAttribute("Wide", p.Size) end
                        p.Size = p:GetAttribute("Wide") * much
                    end
                end
            end
        elseif WAYS[way] then
            thing:PivotTo(was.home * WAYS[way](time()))
        end
    end
end)
