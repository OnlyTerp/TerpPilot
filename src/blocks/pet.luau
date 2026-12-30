-- pet | an animal or helper that follows its player
-- has | in
-- style | cat dog bird slime dragon | cat | what it looks like
-- color | color | orange | its colour
-- gap | 2..20 | 5 | studs it stays behind him
-- lag | 0..3 | 0.3 | how lazily it follows, 0 = at once
-- called | text |  | a name above its head
-- glow | yes no | no | it shines
-- begins | once signal | once | once = every player has one from the start, signal = when a linked block gives it
=== build
local pet = make("Model", store, {Name = NAME})
local function piece(name, size, at, color, shape)
    return make("Part", pet, {Name = name, Size = size, Position = at, Color = color, Shape = shape or "Block", CanCollide = false, CanTouch = false, CanQuery = false})
end
local body = piece("Middle", if STYLE == "slime" then v3(2.2, 1.6, 2.2) else v3(1.3, 1.2, 2.2), v3(0, 1.2, 0), COLOR)
piece("Head", v3(1.3, 1.2, 1.1), v3(0, 1.9, -1.4), COLOR)
for _, x in {-.3, .3} do piece("Eye", v3(.22, .26, .1), v3(x, 2.05, -1.98), INK) end
if STYLE == "cat" or STYLE == "dog" then
    for _, x in {-.45, .45} do piece("Ear", v3(.35, .5, .25), v3(x, 2.65, -1.4), COLOR) for _, z in {-.75, .75} do piece("Leg", v3(.35, .8, .35), v3(x, .4, z), COLOR) end end
    piece("Tail", v3(.25, 1.2, .25), v3(0, 2, 1.15), COLOR)
elseif STYLE == "bird" or STYLE == "dragon" then
    for _, x in {-1.4, 1.4} do piece("Wing", v3(1.7, .2, 1.1), v3(x, 1.7, 0), CREAM) end
    piece("Beak", v3(.4, .3, .5), v3(0, 1.8, -2.1), rgb(255, 180, 60))
end
if GLOW then make("PointLight", body, {Name = "Glow", Color = COLOR, Range = 10, Brightness = 1.5}) end
if CALLED ~= "" then caption(body, CALLED, 2.8) end
pet.PrimaryPart = body
=== server
--use player
--use rootof
local model = game:GetService("ServerStorage"):WaitForChild("@BUILD@")[NAME]
local pets = {}
local high = MIDDLE
local function give(player)
    if not player or pets[player] then return end
    local pet = model:Clone()
    pets[player] = pet
    pet.Parent = build
    local at
    while pet.Parent and player.Parent do
        local dt = task.wait()
        local root = rootOf(player)
        if root then
            at = at or root.Position + Vector3.new(GAP, 0, 0)
            local way = Vector3.new(root.Position.X - at.X, 0, root.Position.Z - at.Z)
            if way.Magnitude > 60 then at = root.Position - way.Unit * GAP      -- he was teleported
            elseif way.Magnitude > GAP then at += way.Unit * (way.Magnitude - GAP) * math.min(1, dt / math.max(LAG, .01)) end
            local floor = root.Position.Y - 3 + high + (if way.Magnitude > GAP + .3 then math.abs(math.sin(time() * 9)) * .6 else 0)
            if way.Magnitude > .5 then pet:PivotTo(CFrame.lookAt(Vector3.new(at.X, floor, at.Z), Vector3.new(root.Position.X, floor, root.Position.Z))) end
        end
    end
    pet:Destroy()
    pets[player] = nil
end
block.Go.Event:Connect(give)
--if begins=once
Players.PlayerAdded:Connect(give)
for _, player in Players:GetPlayers() do task.spawn(give, player) end
--end
