-- boost | changes the player for a while: faster, slower, higher jumps, less gravity, healing, bigger, smaller. As a pad, as water or mud he wades through, or without a look for links (a potion, a shop, a power-up)
-- has | look in out react
-- style | none pad ring water mud hidden | none | what it looks like. hidden = an area nobody sees. none = only a linked block gives it
-- what | speed jump gravity heal size | speed | what changes
-- to | 0..500 | 32 | speed: studs a second, 16 is usual. jump: studs high, 7.2 is usual. gravity: percent, 100 is usual. heal: health points. size: percent, 100 is usual
-- seconds | 0..600 | 5 | how long, 0 = until he dies
-- inside | yes no | no | yes = only while he is in it, for water, mud and special areas
-- shows | yes no | no | the seconds that are left on the screen
-- width | 4..60 | 10 | studs
=== build
local wet = STYLE == "water" or STYLE == "mud"
local heart
if STYLE == "none" then heart = ghost("Middle", v3(1, 1, 1), v3(0, -3, 0)) heart.CanTouch = false
elseif STYLE == "hidden" then heart = ghost("Area", v3(WIDTH, 8, WIDTH), v3(0, 4, 0))
elseif wet then
    part("Water", v3(WIDTH, 2.4, WIDTH), v3(0, 1.2, 0), COLOR, if STYLE == "water" then "Glass" else "Ground", {CanCollide = false, Transparency = if STYLE == "water" then .35 else 0})
    heart = ghost("Area", v3(WIDTH, 8, WIDTH), v3(0, 4, 0))
    for _, x in {-1, 1} do
        part("Bank", v3(1, 1, WIDTH + 2), v3(x * (WIDTH / 2 + .5), .5, 0), STONE, "Rock")
        part("Bank", v3(WIDTH, 1, 1), v3(0, .5, x * (WIDTH / 2 + .5)), STONE, "Rock")
    end
else
    part("Floor", v3(WIDTH, .4, WIDTH), v3(0, .2, 0), COLOR, "Neon", {CanCollide = false, Transparency = if STYLE == "ring" then .6 else 0})
    heart = ghost("Area", v3(WIDTH, 8, WIDTH), v3(0, 4, 0))
    if STYLE == "pad" then for i = -1, 1 do part("Arrow", v3(WIDTH * .5, .1, .6), v3(0, .45, i * WIDTH / 4), CREAM, "Neon", {CanCollide = false}) end end
end
if SHOWS then screenLabel(NAME .. "Left", UDim2.new(.5, 0, .3, 0), v2(.5, 0), UDim2.fromScale(.22, .06), "").Visible = false end
finish(heart)
=== server
--use player
--use rootof
--if style!=none
--use gap
--end
--if message
--use tell
--end
--use happened
local turn = {}                                     -- a new one starts the clock again
local function set(player, on)
    local root = rootOf(player)
    if not root then return end
    local human = player.Character:FindFirstChildOfClass("Humanoid")
    --if what=speed
    human.WalkSpeed = if on then TO else 16
    --end
    --if what=jump
    human.UseJumpPower = false
    human.JumpHeight = if on then TO else 7.2
    --end
    --if what=heal
    if on then human.Health = math.min(human.MaxHealth, human.Health + TO) end
    --end
    --if what=size
    player.Character:ScaleTo(if on then TO / 100 else 1)
    --end
    --if what=gravity
    local force = root:FindFirstChild("Lift")
    if on and not force then                        -- a force that carries part of his weight
        force = Instance.new("VectorForce")
        force.Name = "Lift"
        force.Attachment0 = root:FindFirstChild("RootAttachment")
        force.RelativeTo = Enum.ActuatorRelativeTo.World
        force.ApplyAtCenterOfMass = true
        force.Force = Vector3.new(0, root.AssemblyMass * workspace.Gravity * (1 - TO / 100), 0)
        force.Parent = root
    elseif not on and force then
        force:Destroy()
    end
    --end
end
local function give(player)
    if not player or not rootOf(player) then return end
    set(player, true)
    happened(player)
    --if seconds and what!=heal
    turn[player] = (turn[player] or 0) + 1
    local mine = turn[player]
    for left = SECONDS, 1, -1 do
        --if shows
        player:SetAttribute(NAME .. "Left", left)   -- his screen shows it
        --end
        task.wait(1)
        if turn[player] ~= mine then return end
    end
    --if shows
    player:SetAttribute(NAME .. "Left", 0)
    --end
    set(player, false)
    --end
end
Players.PlayerRemoving:Connect(function(player) turn[player] = nil end)
block.Go.Event:Connect(give)
--if inside
local within = {}
while task.wait(.15) do
    for _, player in Players:GetPlayers() do
        local now = gap(player, heart) == 0
        if now and not within[player] then
            set(player, true)
            happened(player)
        elseif not now and within[player] then
            set(player, false)
        end
        within[player] = now or nil
    end
end
--else
--if style!=none
local ready = {}
heart.Touched:Connect(function(hit)
    local player = playerOf(hit)
    if not player or gap(player, heart) > 2 or time() < (ready[player] or 0) then return end
    ready[player] = time() + 1
    give(player)
end)
--end
--end
=== client
--if shows
local player = game:GetService("Players").LocalPlayer
local line = player:WaitForChild("PlayerGui"):WaitForChild(NAME .. "LeftGui"):WaitForChild(NAME .. "Left")
player:GetAttributeChangedSignal(NAME .. "Left"):Connect(function()
    local left = player:GetAttribute(NAME .. "Left")
    line.Visible = left > 0
    line.Text = `{NAME} {left}`
end)
--end
