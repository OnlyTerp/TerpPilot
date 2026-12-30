-- weather | rain, snow, falling leaves or a sandstorm around the player. It stops for him while he is under a roof
-- has | in
-- kind | rain snow leaves sand | rain | what comes down
-- strength | 1..10 | 5 | how heavy it is in the end
-- builds | 0..600 | 0 | seconds in which it grows from almost nothing to that strength
-- faster | 1..5 | 1 | it falls this many times as fast as usual
-- lasts | 0..3600 | 0 | seconds until it stops, 0 = it goes on
-- begins | once signal | once | signal = when a linked block sets it off
=== build
local looks = {rain = {"smoke_main", rgb(140, 185, 255), .25, 60, 1}, snow = {"sparkles_main", rgb(255, 255, 255), .5, 9, 5}, leaves = {"sparkles_main", rgb(224, 140, 60), .7, 7, 6}, sand = {"smoke_main", rgb(222, 188, 130), 3, 26, 2}}
local look = looks[KIND]
local cloud = part(NAME .. "Cloud", v3(70, 1, 70), v3(0, 32, 0), CREAM, nil, {Transparency = 1, CanCollide = false, CanTouch = false, CanQuery = false})
make("ParticleEmitter", cloud, {Name = NAME, Texture = `rbxasset://textures/particles/{look[1]}.dds`, Color = ColorSequence.new(look[2]), Size = NumberSequence.new(look[3]), Speed = NumberRange.new(look[4] * FASTER), Lifetime = NumberRange.new(math.min(look[5], 40 / look[4])),
    EmissionDirection = "Bottom", Rate = 0, Enabled = BEGINS == "once", SpreadAngle = v2(8, 8), LightInfluence = .6})
=== server
local rain = block[NAME .. "Cloud"][NAME]
local full = STRENGTH * 40
local round = 0
local function run()
    round += 1
    local mine = round
    rain.Enabled = true
    --if builds
    for second = 0, BUILDS do
        rain.Rate = full * math.max(.04, second / BUILDS)
        task.wait(1)
        if mine ~= round then return end
    end
    --else
    rain.Rate = full
    --end
    --if lasts
    task.wait(LASTS)
    if mine == round then rain.Enabled = false end
    --end
end
block.Go.Event:Connect(run)
--if begins=once
run()
--end
=== client
-- Each player has the cloud above himself, and none under a roof
local player = game:GetService("Players").LocalPlayer
local cloud = block:WaitForChild(NAME .. "Cloud")
local rain = cloud:WaitForChild(NAME)
while task.wait(.2) do
    local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
    if root then
        cloud.Position = root.Position + Vector3.new(0, 30, 0)
        local look = RaycastParams.new()
        look.FilterDescendantsInstances = {player.Character}
        look.RespectCanCollide = true
        local roof = workspace:Raycast(root.Position, Vector3.new(0, 60, 0), look)
        rain.LocalTransparencyModifier = if roof then 1 else 0
    end
end
