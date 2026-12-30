-- bouncer | a trampoline, jump pad, spring or mushroom that throws players up when they land on it
-- has | look out react
-- style | trampoline pad mushroom spring | trampoline | what it looks like
-- studs | 8..150 | 25 | how high it throws them
-- ahead | 0..80 | 0 | speed forward as well, away from the start, for launching across a gap
-- squish | yes no | yes | it squashes flat for a moment and springs back
=== build
local heart
if STYLE == "mushroom" then
    part("Stem", v3(3, 2.6, 3), v3(0, 1.3, 0), CREAM, "SmoothPlastic")
    heart = part("Cap", v3(9, 1.8, 9), v3(0, 3.4, 0), COLOR, "Fabric")
    for i, at in {v3(-2.6, 4.35, 1), v3(1.8, 4.35, 2.4), v3(1.4, 4.35, -2.2)} do part("Dot", v3(1.4, .12, 1.4), at, CREAM, nil, {CanCollide = false}) end
elseif STYLE == "pad" then
    part("Rim", v3(8, .6, 8), v3(0, .3, 0), INK, "Metal")
    heart = part("Plate", v3(6.6, .6, 6.6), v3(0, .8, 0), COLOR, "Neon")
elseif STYLE == "spring" then
    part("Foot", v3(5, .5, 5), v3(0, .25, 0), INK, "Metal")
    for i = 1, 3 do part("Coil", v3(3.6 - i * .2, .35, 3.6 - i * .2), v3(0, .2 + i * .7, 0), STONE, "Metal", {CanCollide = false}) end
    heart = part("Plate", v3(5.6, .7, 5.6), v3(0, 2.9, 0), COLOR, "Metal")
else
    for _, x in {-1, 1} do
        part("Rim", v3(1, 1, 12), v3(x * 5.5, 2, 0), INK, "Metal")
        part("Rim", v3(10, 1, 1), v3(0, 2, x * 5.5), INK, "Metal")
        for _, z in {-1, 1} do part("Leg", v3(.8, 2, .8), v3(x * 5.4, 1, z * 5.4), INK, "Metal") end
    end
    heart = part("Mat", v3(10, .6, 10), v3(0, 2, 0), COLOR, "Fabric")
end
finish(heart)
=== server
--use player
--if message
--use tell
--end
--use happened
local TweenService = game:GetService("TweenService")
local ready = {}
local shape = heart.Size
heart.Touched:Connect(function(hit)                 -- the jump itself is on his own PC, see the script Launch
    local player = playerOf(hit)
    if not player or time() < (ready[player] or 0) then return end
    ready[player] = time() + .6
    happened(player)
    --if squish
    TweenService:Create(heart, TweenInfo.new(.14, Enum.EasingStyle.Quad, Enum.EasingDirection.Out, 0, true), {Size = shape * Vector3.new(1.06, .3, 1.06)}):Play()
    --end
end)
Players.PlayerRemoving:Connect(function(player) ready[player] = nil end)
=== client
local player = game:GetService("Players").LocalPlayer
local heart = block:WaitForChild(HEART)
local speed = math.sqrt(2 * workspace.Gravity * STUDS)     -- as fast as it takes to rise that high
local ready = 0
heart.Touched:Connect(function(hit)
    local body = player.Character
    local root = body and body:FindFirstChild("HumanoidRootPart")
    if not root or not hit:IsDescendantOf(body) or time() < ready then return end
    ready = time() + .5
    root.AssemblyLinearVelocity = Vector3.new(root.AssemblyLinearVelocity.X, speed, if AHEAD > 0 then -AHEAD else root.AssemblyLinearVelocity.Z)
end)
