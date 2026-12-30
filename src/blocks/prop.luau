-- prop | scenery, a thing that stands there: to sit on, climb, cross, walk through or only to look at
-- has | look in
-- what | bench lamp campfire tree bush flower rock crystal fence bridge ladder house cave tower waterfall pond fountain statue flag windmill scarecrow barrel arch cloud butterfly ring sofa table wall path mushroom pillar ramp | bench | what it is. house and cave have a room to walk into, ramp is a slippery slide with a ladder at its high end, tower has stairs, waterfall can be walked through
-- begins | once signal | once | signal = it is not there until a linked block sets it off: something that is built, crafted or unlocked
-- count | 1..20 | 1 | how many beside each other
-- width | 0..60 | 0 | studs across, for fence (a square around that much room), bridge, wall, path, pond; 0 = usual
=== build
local heart
local function one(x, z, n)
    local at = v3(x, 0, z)
    local function p(name, size, where, color, material, more) return part(name, size, at + where, color, material, more) end
    local function soft(name, size, where, color, material) return p(name, size, where, color, material, {CanCollide = false}) end
    local dark = COLOR:Lerp(INK, .35)
    local W = WIDTH
    if WHAT == "bench" or WHAT == "sofa" then
        local seat = make("Seat", block, {Name = "Seat", Size = v3(7, .6, 2.6), Position = at + v3(0, 1.8, 0), Color = COLOR, Material = if WHAT == "sofa" then "Fabric" else "WoodPlanks"})
        p("Back", v3(7, 2.4, .5), v3(0, 3.2, -1.2), dark, if WHAT == "sofa" then "Fabric" else "WoodPlanks")
        for _, a in {-2.8, 2.8} do p("Leg", v3(.5, 1.5, 2.2), v3(a, .75, 0), INK, "Metal") end
        return seat
    elseif WHAT == "lamp" then
        p("Pole", v3(.5, 9, .5), v3(0, 4.5, 0), INK, "Metal")
        local bulb = soft("Bulb", v3(1.8, 1.8, 1.8), v3(0, 9.6, 0), COLOR, "Neon")
        make("PointLight", bulb, {Name = "Light", Color = COLOR, Range = 26, Brightness = 2})
        return bulb
    elseif WHAT == "campfire" then
        for i = 0, 2 do make("Part", block, {Name = "Log", Size = v3(4, .7, .7), CFrame = cf(at.X, .4, at.Z) * CFrame.Angles(0, math.rad(i * 60), 0), Color = WOOD, Material = "Wood"}) end
        for i = 0, 7 do p("Stone", v3(1.1, .8, 1.1), v3(math.sin(i * .785) * 2.7, .4, math.cos(i * .785) * 2.7), STONE, "Rock") end
        local fire = soft("Fire", v3(1.6, 1.8, 1.6), v3(0, 1.5, 0), COLOR, "Neon")
        puffs(fire, "Flames", "fire", 22)
        make("PointLight", fire, {Name = "Light", Color = COLOR, Range = 24, Brightness = 2})
        return fire
    elseif WHAT == "tree" then
        local trunk = p("Trunk", v3(1.8, 9, 1.8), v3(0, 4.5, 0), WOOD, "Wood")
        soft("Leaves", v3(9, 5, 9), v3(0, 10, 0), COLOR, "Grass") soft("Leaves", v3(6, 4, 6), v3(0, 13.5, 0), COLOR:Lerp(CREAM, .15), "Grass")
        return trunk
    elseif WHAT == "bush" then
        soft("Leaf", v3(3, 2.4, 3), v3(1.6, 1.2, .4), dark, "Grass")
        return soft("Leaves", v3(4, 3.2, 3.6), v3(0, 1.6, 0), COLOR, "Grass")
    elseif WHAT == "flower" then
        soft("Stem", v3(.2, 2, .2), v3(0, 1, 0), rgb(80, 160, 70), "Grass")
        for i = 0, 4 do soft("Petal", v3(.7, .3, .7), v3(math.sin(i * 1.257) * .6, 2, math.cos(i * 1.257) * .6), COLOR) end
        return soft("Eye", v3(.6, .5, .6), v3(0, 2.1, 0), rgb(255, 214, 80), "Neon")
    elseif WHAT == "rock" then
        p("Stone", v3(3, 2, 2.6), v3(2.4, 1, .6), dark, "Rock")
        return p("Rock", v3(5, 3.6, 4), v3(0, 1.8, 0), COLOR, "Rock")
    elseif WHAT == "crystal" then
        local main
        for i, c in {{0, 6, 0}, {-1.5, 3.6, -16}, {1.6, 4.2, 18}} do
            local q = make("Part", block, {Name = "Crystal", Size = v3(1.4, c[2], 1.4), CFrame = cf(at.X + c[1], c[2] / 2 - .2, at.Z) * CFrame.Angles(0, math.rad(45), math.rad(-c[3])), Color = COLOR, Material = "Glass"})
            main = main or q
        end
        return main
    elseif WHAT == "fence" then
        local w = if W > 0 then W else 20
        local post
        for i = 0, math.floor(w / 4) do
            for _, side in {-1, 1} do
                local t = -w / 2 + i * w / math.floor(w / 4)
                post = p("Post", v3(.6, 4, .6), v3(t, 2, side * w / 2), dark, "Wood")
                if not (side == 1 and false) then p("Post", v3(.6, 4, .6), v3(side * w / 2, 2, t), dark, "Wood") end
            end
        end
        for _, y in {1.4, 3} do
            for _, side in {-1, 1} do p("Rail", v3(.3, .6, w), v3(side * w / 2, y, 0), COLOR, "Wood") end
            p("Rail", v3(w, .6, .3), v3(0, y, -w / 2), COLOR, "Wood")
            for _, side in {-1, 1} do p("Rail", v3(w / 2 - 3, .6, .3), v3(side * (w / 4 + 1.5), y, w / 2), COLOR, "Wood") end      -- a gap to walk in
        end
        return post
    elseif WHAT == "bridge" then
        local w = if W > 0 then W else 24
        local deck = p("Deck", v3(8, .8, w), v3(0, 3.6, 0), COLOR, "WoodPlanks")
        for _, x in {-1, 1} do p("Rail", v3(.4, .5, w), v3(x * 3.8, 6.4, 0), dark, "Wood") for i = 0, 4 do p("Post", v3(.5, 2.6, .5), v3(x * 3.8, 5.2, -w / 2 + i * w / 4), dark, "Wood") end end
        for _, side in {-1, 1} do
            for i = 1, 4 do p("Step", v3(8, .9, 2), v3(0, i * .9 - .45, side * (w / 2 + 9 - i * 2)), STONE, "Slate") end
            p("Foot", v3(7, 3.2, 1.4), v3(0, 1.6, side * (w / 2 - 1)), STONE, "Slate")
        end
        return deck
    elseif WHAT == "ladder" then
        return make("TrussPart", block, {Name = "Ladder", Size = v3(2, 16, 2), Position = at + v3(0, 8, 0), Color = COLOR, Material = "Metal"})
    elseif WHAT == "house" or WHAT == "cave" then
        local rock = WHAT == "cave"
        local wall = if rock then "Rock" else "Brick"
        local floor = p("Room", v3(18, .4, 16), v3(0, .2, 0), if rock then dark else WOOD, if rock then "Ground" else "WoodPlanks")
        p("Wall", v3(1, 11, 16), v3(-9.5, 5.5, 0), COLOR, wall) p("Wall", v3(1, 11, 16), v3(9.5, 5.5, 0), COLOR, wall) p("Wall", v3(20, 11, 1), v3(0, 5.5, -8.5), COLOR, wall)
        p("Wall", v3(6, 11, 1), v3(-6.5, 5.5, 8.5), COLOR, wall) p("Wall", v3(6, 11, 1), v3(6.5, 5.5, 8.5), COLOR, wall) p("Lintel", v3(8, 2.4, 1), v3(0, 9.8, 8.5), dark, wall)
        p("Roof", v3(21, 1, 19), v3(0, 11.5, 0), dark, if rock then "Rock" else "WoodPlanks")
        if rock then for i = 0, 5 do p("Boulder", v3(5, 4, 4), v3(-9 + i * 3.6, 12, (i % 2) * 5 - 3), COLOR, "Rock") end
        else for _, x in {-6.5, 6.5} do p("Window", v3(3, 3, 1.1), v3(x, 6, 8.5), rgb(255, 232, 160), "Neon") end end
        return floor
    elseif WHAT == "tower" then
        local top = p("Top", v3(14, 1, 14), v3(0, 30, 0), dark, "WoodPlanks")
        p("Core", v3(5, 30, 5), v3(0, 15, 0), COLOR, "Brick")
        for i = 1, 28 do
            local turn = math.rad(i * 30)
            make("Part", block, {Name = "Stair", Size = v3(4.4, .8, 3), CFrame = cf(at.X, i * 1.05, at.Z) * CFrame.Angles(0, turn, 0) * cf(4.6, 0, 0), Color = STONE, Material = "Slate"})
        end
        return top
    elseif WHAT == "waterfall" then
        for _, x in {-1, 1} do p("Cliff", v3(5, 18, 5), v3(x * 7.5, 9, 0), STONE, "Rock") end
        p("Ledge", v3(20, 3, 6), v3(0, 19, -.5), STONE, "Rock")
        local water = p("Water", v3(10, 18, 1), v3(0, 9, 1.4), COLOR, "Glass", {CanCollide = false, Transparency = .3})
        puffs(water, "Spray", "splash", 26)
        soft("Basin", v3(14, .5, 6), v3(0, .25, 4), COLOR, "Glass")
        return water
    elseif WHAT == "pond" then
        local w = if W > 0 then W else 14
        for i = 0, 11 do p("Stone", v3(w * .27, 1, 1.4), v3(math.sin(i * .5236) * w / 2, .5, math.cos(i * .5236) * w / 2), STONE, "Rock").Orientation = v3(0, i * 30, 0) end
        return soft("Water", v3(w * .92, .5, w * .92), v3(0, .3, 0), COLOR, "Glass")
    elseif WHAT == "fountain" then
        for i = 0, 7 do p("Rim", v3(4.6, 1.6, 1), v3(math.sin(i * .7854) * 5, .8, math.cos(i * .7854) * 5), STONE, "Marble").Orientation = v3(0, i * 45, 0) end
        p("Column", v3(1.6, 5, 1.6), v3(0, 2.5, 0), STONE, "Marble") p("Bowl", v3(4, .7, 4), v3(0, 5.2, 0), STONE, "Marble")
        local water = soft("Water", v3(9, .4, 9), v3(0, .9, 0), COLOR, "Glass")
        puffs(soft("Jet", v3(.6, .6, .6), v3(0, 6, 0), COLOR, "Neon"), "Spray", "splash", 24)
        return water
    elseif WHAT == "statue" then
        p("Base", v3(5, 1.4, 5), v3(0, .7, 0), dark, "Marble") p("Block", v3(3.4, 2, 3.4), v3(0, 2.4, 0), COLOR, "Marble")
        p("Legs", v3(1.6, 2.4, 1), v3(0, 4.6, 0), COLOR, "Marble") p("Arms", v3(4.4, .9, .9), v3(0, 7.2, 0), COLOR, "Marble") p("Head", v3(1.3, 1.3, 1.3), v3(0, 8.7, 0), COLOR, "Marble")
        return p("Chest", v3(2.2, 2.4, 1.1), v3(0, 6.8, 0), COLOR, "Marble")
    elseif WHAT == "flag" then
        p("Pole", v3(.4, 14, .4), v3(-2.2, 7, 0), INK, "Metal")
        local cloth = soft("Cloth", v3(4.4, 2.8, .2), v3(.2, 12.2, 0), COLOR, "Fabric")
        cloth:SetAttribute("Motion", "wave")
        return cloth
    elseif WHAT == "windmill" then
        p("Tower", v3(6, 16, 6), v3(0, 8, 0), COLOR, "Brick") p("Cap", v3(7, 3, 7), v3(0, 17.4, 0), dark, "WoodPlanks")
        local wheel = make("Model", block, {Name = "Wheel"})
        for i = 0, 1 do make("Part", wheel, {Name = "Sail", Size = v3(1.6, 18, .3), CFrame = cf(at.X, 15, at.Z + 3.6) * CFrame.Angles(0, 0, math.rad(i * 90)), Color = CREAM, Material = "Fabric", CanCollide = false}) end
        wheel:SetAttribute("Motion", "roll")
        return block.Tower
    elseif WHAT == "scarecrow" then
        p("Pole", v3(.5, 7, .5), v3(0, 3.5, 0), WOOD, "Wood") soft("Arms", v3(6, .5, .5), v3(0, 5.2, 0), WOOD, "Wood") soft("Head", v3(1.5, 1.5, 1.5), v3(0, 7.4, 0), rgb(236, 206, 140), "Fabric") soft("Hat", v3(2.6, .3, 2.6), v3(0, 8.3, 0), WOOD, "Fabric")
        return soft("Shirt", v3(2.2, 2.6, 1.2), v3(0, 5, 0), COLOR, "Fabric")
    elseif WHAT == "barrel" then
        for _, y in {.9, 3} do soft("Band", v3(3.1, .3, 3.1), v3(0, y, 0), INK, "Metal") end
        return p("Barrel", v3(3, 4, 3), v3(0, 2, 0), COLOR, "WoodPlanks")
    elseif WHAT == "arch" then
        for _, x in {-1, 1} do p("Pillar", v3(2.4, 13, 2.4), v3(x * 6.4, 6.5, 0), COLOR, "Marble") end
        return p("Top", v3(17, 2.4, 3), v3(0, 14.2, 0), COLOR, "Marble")
    elseif WHAT == "cloud" then
        for i, c in {{-4, 0, 6}, {4, .4, 7}, {0, 2, 6}} do soft("Puff", v3(c[3], 4, 5), v3(c[1], 34 + c[2], 0), COLOR, "SmoothPlastic").Shape = Enum.PartType.Ball end
        return soft("Cloud", v3(9, 3.4, 6), v3(0, 34, 0), COLOR, "SmoothPlastic")
    elseif WHAT == "butterfly" then
        local bug = make("Model", block, {Name = "Bug"})
        local body = make("Part", bug, {Name = "Body", Size = v3(.2, .2, 1), Position = at + v3(0, 4, 0), Color = INK, CanCollide = false})
        for _, x in {-.6, .6} do make("Part", bug, {Name = "Wing", Size = v3(1, .06, .9), CFrame = cf(at.X + x, 4.15, at.Z) * CFrame.Angles(0, 0, math.rad(x * 40)), Color = COLOR, Material = "Neon", CanCollide = false}) end
        bug:SetAttribute("Motion", "flap")
        return body
    elseif WHAT == "ring" then
        local w = if W > 0 then W else 14
        local first
        for i = 0, 15 do local q = soft("Glow", v3(w * .21, .4, .7), v3(math.sin(i * .3927) * w / 2, .25, math.cos(i * .3927) * w / 2), COLOR, "Neon") q.Orientation = v3(0, i * 22.5, 0) first = first or q end
        return first
    elseif WHAT == "table" then
        for _, a in {-2.6, 2.6} do for _, b in {-1.4, 1.4} do p("Leg", v3(.5, 2.8, .5), v3(a, 1.4, b), dark, "Wood") end end
        return p("Top", v3(6.4, .5, 3.8), v3(0, 3, 0), COLOR, "WoodPlanks")
    elseif WHAT == "wall" then
        local w = if W > 0 then W else 16
        p("Cap", v3(w + .6, .7, 2.2), v3(0, 9.3, 0), dark, "Slate")
        return p("Wall", v3(w, 9, 1.6), v3(0, 4.5, 0), COLOR, "Brick")
    elseif WHAT == "ramp" then
        make("TrussPart", block, {Name = "Ladder", Size = v3(2, 12, 2), Position = at + v3(0, 6, 13.1), Color = dark, Material = "Metal"})
        p("Landing", v3(9, 1, 4), v3(0, 9.6, 10), dark, "WoodPlanks")
        local slope = make("WedgePart", block, {Name = "Slope", Size = v3(9, 10, 18), CFrame = cf(at.X, at.Y + 5, at.Z - 1), Color = COLOR, Material = "SmoothPlastic"})
        slope.CustomPhysicalProperties = PhysicalProperties.new(.9, 0, 0, 100, 1)
        return slope
    elseif WHAT == "path" then
        local w = if W > 0 then W else 24
        for i = 0, math.floor(w / 4) - 1 do soft("Slab", v3(5, .2, 3.4), v3((i % 2) * .8 - .4, .1, w / 2 - 2 - i * 4), if i % 2 == 0 then COLOR else dark, "Slate") end
        return block.Slab
    elseif WHAT == "mushroom" then
        p("Stem", v3(1.6, 4, 1.6), v3(0, 2, 0), CREAM)
        for i, d in {v3(-1.5, 5.35, .8), v3(1.2, 5.35, -1)} do soft("Dot", v3(1, .12, 1), d, CREAM) end
        return p("Cap", v3(6, 1.6, 6), v3(0, 4.5, 0), COLOR, "Fabric")
    end
    p("Foot", v3(4, 1, 4), v3(0, .5, 0), dark, "Marble") p("Head", v3(4, 1, 4), v3(0, 13, 0), dark, "Marble")
    return p("Pillar", v3(2.8, 12, 2.8), v3(0, 6.6, 0), COLOR, "Marble")
end
local step = STEP
for i = 1, COUNT do
    local h = one(((i - 1) % 5 - (math.min(COUNT, 5) - 1) / 2) * step, -((i - 1) // 5) * step, i)
    heart = heart or h
end
finish(heart)
=== server
--if begins=signal
-- Not there yet: every piece is kept as it is and only hidden
local pieces = {}
for _, p in block:GetDescendants() do
    if p:IsA("BasePart") then pieces[p] = {see = p.Transparency, solid = p.CanCollide} elseif p:IsA("Light") or p:IsA("ParticleEmitter") or p:IsA("BillboardGui") then pieces[p] = {on = p.Enabled} end
end
local function show(yes)
    for p, was in pieces do
        if was.on ~= nil then p.Enabled = yes and was.on else
            p.Transparency = if yes then was.see else 1
            p.CanCollide = yes and was.solid
            p.CanTouch = yes
        end
    end
end
show(false)
block.Go.Event:Connect(function() show(true) end)
--end
