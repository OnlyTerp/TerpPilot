-- vehicle | a car, cart or boat on wheels to sit in and drive with the keys, a thumbstick or a controller
-- has | in out react
-- style | car truck kart | car | what it looks like
-- color | color | red | its colour
-- speed | 5..150 | 50 | studs a second
-- turns | 0.5..6 | 2 | how fast it steers
-- count | 1..4 | 1 | how many
=== build
for i = 1, COUNT do
    local car = make("Model", block, {Name = if COUNT == 1 then NAME else NAME .. i})
    local x = (i - (COUNT + 1) / 2) * 10
    local function piece(name, class, size, at, color, material)
        local p = make(class, car, {Name = name, Size = size, Position = at + v3(x, 0, 0), Color = color, Material = material or "SmoothPlastic", Anchored = false, Massless = name ~= "Chassis", CanCollide = name == "Chassis" or name == "Seat"})
        if name ~= "Chassis" then weld(car.Chassis, p) end
        return p
    end
    local long = if STYLE == "truck" then 14 elseif STYLE == "kart" then 7 else 11
    local chassis = piece("Chassis", "Part", v3(5.6, 1.4, long), v3(0, 1.1, 0), COLOR, "Metal")
    chassis.CustomPhysicalProperties = PhysicalProperties.new(1, 0, 0, 100, 1)       -- it glides, the wheels are for the eyes
    piece("Seat", "VehicleSeat", v3(2, .6, 2), v3(-1, 2.1, .6), INK)
    if STYLE ~= "kart" then
        piece("Hood", "Part", v3(5.4, 1, 3), v3(0, 2.2, -long / 2 + 1.7), COLOR, "Metal")
        piece("Shield", "Part", v3(5, 1.8, .2), v3(0, 3.3, -long / 2 + 3.3), rgb(170, 220, 255), "Glass").Transparency = .4
        piece("Tail", "Part", v3(5.4, if STYLE == "truck" then 2.6 else 1, if STYLE == "truck" then 6 else 2.6), v3(0, if STYLE == "truck" then 3 else 2.2, long / 2 - (if STYLE == "truck" then 3.1 else 1.5)), COLOR, "Metal")
    end
    for _, a in {-1, 1} do
        for _, b in {-1, 1} do
            local wheel = piece("Wheel", "Part", v3(.9, 2.2, 2.2), v3(a * 3, 1.15, b * (long / 2 - 1.8)), rgb(30, 32, 38))
            wheel.Shape = Enum.PartType.Cylinder
        end
        piece("Light", "Part", v3(1, .6, .2), v3(a * 1.8, 1.5, -long / 2 - .1), rgb(255, 240, 180), "Neon")
    end
    local middle = make("Attachment", chassis, {Name = "Middle"})
    make("LinearVelocity", chassis, {Name = "Drive", Attachment0 = middle, RelativeTo = "Attachment0", ForceLimitMode = "PerAxis", MaxAxesForce = v3(60000, 0, 60000), VectorVelocity = v3(0, 0, 0), Enabled = false})
    make("AngularVelocity", chassis, {Name = "Steer", Attachment0 = middle, RelativeTo = "Attachment0", MaxTorque = 200000, AngularVelocity = v3(0, 0, 0), Enabled = false})
    noise(chassis)
    car.PrimaryPart = chassis
    car:PivotTo(cf(AT_X, AT_Y, AT_Z) * CFrame.Angles(0, math.rad(AT_TURN), 0) * car:GetPivot())
end
=== server
--use player
--if message
--use tell
--end
local function run(car)
    local seat, drive, steer = car:WaitForChild("Seat"), car.Chassis.Drive, car.Chassis.Steer
    seat:GetPropertyChangedSignal("Occupant"):Connect(function()
        local human = seat.Occupant
        drive.Enabled, steer.Enabled = human ~= nil, human ~= nil
        local player = human and Players:GetPlayerFromCharacter(human.Parent)
        if not player then return end
        --if sound
        car.Chassis.Sound:Play()
        --end
        --if message
        tell(player, MESSAGE)
        --end
        block:SetAttribute("Times", (block:GetAttribute("Times") or 0) + 1)
        block.Did:Fire(player)
    end)
    while true do
        task.wait()
        if seat.Occupant then
            local want = Vector3.new(0, 0, -seat.ThrottleFloat * SPEED)
            drive.VectorVelocity = drive.VectorVelocity:Lerp(want, .06)
            local rolling = math.clamp(-drive.VectorVelocity.Z / 12, -1, 1)
            steer.AngularVelocity = Vector3.new(0, -seat.SteerFloat * TURNS * rolling, 0)
        end
    end
end
for _, car in block:GetChildren() do if car:IsA("Model") then task.spawn(run, car) end end
block.Go.Event:Connect(function(player)             -- a linked block puts him into the first free one
    for _, car in block:GetChildren() do
        local human = player and player.Character and player.Character:FindFirstChildOfClass("Humanoid")
        if human and car:IsA("Model") and not car.Seat.Occupant then return car.Seat:Sit(human) end
    end
end)
