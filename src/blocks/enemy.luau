-- enemy | something that fights the player: zombie, slime, ghost, robot, spider, guard, boss
-- has | look in out react
-- also | Saw | it notices a player
-- style | zombie slime ghost robot spider guard | zombie | what it looks like. A boss is one of these with a bigger size and more health
-- count | 1..12 | 1 | how many
-- moves | chase patrol still | chase | chase = runs after a player it sees, patrol = walks to and fro and only hits who comes close
-- health | 1..10000 | 100 | health of each
-- damage | 0..100 | 10 | health a hit takes from the player
-- speed | 1..40 | 9 | studs a second, 16 is a walking player
-- sees | 5..200 | 30 | studs
-- wait | 0.3..30 | 1.5 | seconds of pause after each attack
-- warns | 0..5 | 0 | it glows red this many seconds before it hits
-- rage | yes no | no | below half its health it gets red and faster
-- fades | yes no | no | it fades in and out while it moves, for ghosts
-- bar | yes no | yes | a health bar above it
-- drops | item |  | the number the player gets for beating one, like Coins
-- worth | 0..100000 | 5 | how many of them
-- back | 0..600 | 8 | seconds until a beaten one is back, 0 = never
-- begins | once signal | once | signal = they only appear when a linked block sets it off, and each time after that the beaten ones come again, for waves
=== build
local heart
local skins = {zombie = {rgb(118, 168, 92), rgb(70, 84, 120), rgb(58, 60, 74)}, robot = {rgb(176, 188, 204), rgb(96, 112, 138), rgb(60, 68, 84)}, guard = {rgb(236, 190, 150), rgb(64, 74, 100), INK}, ghost = {rgb(228, 238, 255), rgb(228, 238, 255), rgb(206, 220, 250)}}
for i = 1, COUNT do
    local wide = 6 * SIZE
    local at = v3(((i - 1) % 4 - (math.min(COUNT, 4) - 1) / 2) * wide, 0, -((i - 1) // 4) * wide)
    local body, root_
    if skins[STYLE] then
        local skin = skins[STYLE]
        body, root_ = figure(NAME .. i, SIZE, if PAINT then COLOR else skin[1], if PAINT then COLOR else skin[2], skin[3])
        if STYLE == "ghost" then for _, p in body:GetChildren() do if p.Name ~= "HumanoidRootPart" then p.Transparency = .35 end end end
    else
        body = make("Model", block, {Name = NAME .. i})
        local color = if PAINT then COLOR elseif STYLE == "slime" then rgb(96, 208, 120) else rgb(72, 58, 84)
        local function piece(name, size, x, y, z, c, shape)
            return make("Part", body, {Name = name, Size = size * SIZE, Position = v3(x, y, z) * SIZE, Color = c, CanCollide = false, Anchored = name == "HumanoidRootPart", Shape = shape or "Block", Material = if STYLE == "slime" then "Glass" else "SmoothPlastic", Transparency = 0})
        end
        root_ = piece("HumanoidRootPart", if STYLE == "slime" then v3(4, 3, 4) else v3(3, 2, 4), 0, if STYLE == "slime" then 1.5 else 2, 0, color)
        local more = {piece("Head", v3(1.8, 1.4, 1.4), 0, if STYLE == "slime" then 1.9 else 2.4, 2, color)}
        for _, x in {-.5, .5} do table.insert(more, piece("Eye", v3(.4, .5, .3), x, if STYLE == "slime" then 2.1 else 2.7, 2.7, CREAM)) end
        if STYLE == "spider" then for _, x in {-1, 1} do for z = -1, 1 do table.insert(more, piece("Leg", v3(2.6, .4, .4), x * 2.5, 1.2, z * 1.3, INK)) end end end
        for _, p in more do weld(root_, p) end
        body.PrimaryPart = root_
        root_.CFrame = root_.CFrame * CFrame.Angles(0, 0, 0)
    end
    body:PivotTo(cf(at.X, body:GetPivot().Y, at.Z))
    make("Humanoid", body, {DisplayName = if LABEL ~= "" then LABEL else NAME, MaxHealth = HEALTH, Health = HEALTH, RequiresNeck = false, HealthDisplayType = "AlwaysOff"})
    if BAR then
        local sign = make("BillboardGui", root_, {Name = "Bar", Size = UDim2.fromOffset(90, 12), StudsOffsetWorldSpace = v3(0, 4.2 * SIZE, 0), MaxDistance = 70})
        local back = make("Frame", sign, {Name = "Back", Size = UDim2.fromScale(1, 1), BackgroundColor3 = INK})
        make("UICorner", back, {CornerRadius = UDim.new(.5, 0)})
        local fill = make("Frame", back, {Name = "Fill", Size = UDim2.fromScale(1, 1), BackgroundColor3 = rgb(120, 220, 110)})
        make("UICorner", fill, {CornerRadius = UDim.new(.5, 0)})
    end
    heart = heart or root_
end
SIZE = 1
finish(heart)
=== server
--use player
--use rootof
--use gap
--if message
--use tell
--end
--use happened
local REACH = 2.5 * math.max(1, SIZE)               -- a big one reaches further
local function live(model)
    local place = model:GetPivot()
    local body, root, human, speed, seen
    local function show(yes)
        for _, p in body:GetDescendants() do
            if p:IsA("BasePart") and p.Name ~= "HumanoidRootPart" or p == root and body:FindFirstChild("Eye") then p.Transparency = if yes then model:GetAttribute("See") or 0 else 1 end
        end
    end
    local function nearest()
        local best, far
        for _, player in Players:GetPlayers() do
            local d = gap(player, root)
            if d <= SEES and (not far or d < far) then best, far = player, d end
        end
        return best, far
    end
    local function go(goal, dt)                     -- one step towards a place, around what stands in the way
        local flat = Vector3.new(goal.X, root.Position.Y, goal.Z) - root.Position
        if flat.Magnitude < .5 then return true end
        local look = RaycastParams.new()
        look.FilterDescendantsInstances = {block}
        look.RespectCanCollide = true
        local way = flat.Unit
        for _, turn in {0, 40, -40, 80, -80} do
            local try = CFrame.Angles(0, math.rad(turn), 0):VectorToWorldSpace(flat.Unit)
            local hit = workspace:Raycast(root.Position, try * 4, look)
            if not hit or Players:GetPlayerFromCharacter(hit.Instance.Parent) then way = try break end
        end
        local at = root.Position + way * math.min(flat.Magnitude, speed * dt)
        local swing = math.sin(time() * speed) * .05
        body:PivotTo(CFrame.lookAt(at, at + way) * CFrame.Angles(0, 0, swing))
        return false
    end
    while true do
        body, speed, seen = model, SPEED, false
        root, human = body.PrimaryPart, body:FindFirstChildOfClass("Humanoid")
        human:SetStateEnabled(Enum.HumanoidStateType.Dead, false)      -- a Humanoid that has died can never come back, so it only pretends
        body:PivotTo(place)
        human.Health = HEALTH
        show(true)
        local colors = {}
        for _, p in body:GetChildren() do if p:IsA("BasePart") then colors[p] = p.Color end end
        local function paint(red) for p, c in colors do p.Color = if red then Color3.fromRGB(235, 50, 50) else c end end
        --if bar
        root.Bar.Enabled = true
        local watch = human.HealthChanged:Connect(function(n) root.Bar.Back.Fill.Size = UDim2.fromScale(math.clamp(n / HEALTH, 0, 1), 1) end)
        root.Bar.Back.Fill.Size = UDim2.fromScale(1, 1)
        --end
        local killer
        local side, raging = 1, false
        while human.Health > 0 do
            local dt = task.wait()
            local player, far = nearest()
            if player then killer = player end
            if not player then seen = false end
            if player and not seen then
                seen = true
                block.Saw:Fire(player)
                --if roars
                heart.Sound:Play()
                --if shake
                shared.Screen:FireAllClients("shake", .6)
                --end
                --end
            end
            --if rage
            if not raging and human.Health <= HEALTH / 2 then
                raging, speed = true, SPEED * 1.6
                paint(true)
            end
            --end
            --if fades
            for p in colors do if p ~= root then p.Transparency = .5 + math.sin(time() * 2) * .45 end end
            --end
            if player and far <= REACH then
                --if warns
                paint(true)
                task.wait(WARNS)                    -- the player can still step away
                paint(raging)
                --end
                if gap(player, root) <= REACH + 1.5 and human.Health > 0 then player.Character:FindFirstChildOfClass("Humanoid"):TakeDamage(DAMAGE) end
                task.wait(WAIT)
            --if moves=chase
            elseif player then
                go(rootOf(player).Position, dt)
            --end
            --if moves=patrol
            else
                if go((place * CFrame.new(side * 9, 0, 0)).Position, dt) then side = -side end
            --end
            end
        end
        --if bar
        watch:Disconnect()
        root.Bar.Enabled = false
        --end
        paint(false)
        show(false)
        --if drops
        if killer then killer:SetAttribute(DROPS, (killer:GetAttribute(DROPS) or 0) + WORTH) end
        --end
        happened(killer)
        body:PivotTo(place - Vector3.new(0, 60, 0)) -- out of the way until it is back
        if BACK == 0 then                           -- until the next wave
            human.Health = HEALTH
            return
        end
        task.wait(BACK)
    end
end
--if begins=once
for i = 1, COUNT do task.spawn(live, block[NAME .. i]) end
--else
local places = {}
for i = 1, COUNT do                                 -- they wait below the ground
    local model = block[NAME .. i]
    places[i] = model:GetPivot()
    model:PivotTo(places[i] - Vector3.new(0, 60, 0))
end
local awake = {}
block.Go.Event:Connect(function()
    for i = 1, COUNT do
        if not awake[i] then
            awake[i] = true
            block[NAME .. i]:PivotTo(places[i])
            task.spawn(function()
                live(block[NAME .. i])
                awake[i] = nil
            end)
        end
    end
end)
--end
