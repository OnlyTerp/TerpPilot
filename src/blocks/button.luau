-- button | something a player uses or steps on: a button, pad, lever, bell, and working places like a rock to mine, a plot to harvest, a furnace, oven, workbench, sales counter or well
-- has | look out gate react reward
-- style | stand pad lever bell rock plot tree furnace oven bench counter well machine | stand | what it looks like. A pad is stepped on, everything else is used with a key
-- text | text | Use | the word on it, what he does: Press, Mine, Bake, Sell
-- wait | 0..3600 | 1 | seconds until it works again
-- hold | 0..10 | 0 | seconds he has to hold the key
-- all | yes no | no | yes = it takes everything he has of `needs` at once and gives `worth` for each of them, for selling and smelting
=== build
local heart
if STYLE == "pad" then
    part("Rim", v3(7, .5, 7), v3(0, .25, 0), INK, "Slate")
    heart = part("Plate", v3(6, .5, 6), v3(0, .6, 0), COLOR, "Neon")
    caption(heart, TEXT, 4, "Word")
elseif STYLE == "lever" then
    part("Base", v3(3, 3, 3), v3(0, 1.5, 0), STONE, "Slate")
    heart = part("Handle", v3(.5, 3, .5), v3(0, 4.2, 0), COLOR, "Metal")
elseif STYLE == "bell" then
    for _, x in {-2.5, 2.5} do part("Post", v3(.8, 8, .8), v3(x, 4, 0), WOOD, "Wood") end
    part("Beam", v3(6.4, .8, 1), v3(0, 8.2, 0), WOOD, "Wood")
    heart = part("Bell", v3(2.6, 2.6, 2.6), v3(0, 6.2, 0), COLOR, "Metal", {Shape = Enum.PartType.Ball})
elseif STYLE == "rock" then
    heart = part("Rock", v3(6, 5, 5), v3(0, 2.5, 0), STONE, "Rock")
    for i, at in {v3(-1.6, 3.4, 2.5), v3(1.2, 2, 2.6), v3(.2, 4.4, 2.2), v3(2.9, 3.4, .6)} do part("Vein", v3(1.1, 1, .7), at, COLOR, "Neon") end
elseif STYLE == "plot" then
    heart = part("Soil", v3(9, 1, 7), v3(0, .5, 0), rgb(104, 74, 50), "Ground")
    for x = -1, 1 do for z = -1, 1 do part("Plant", v3(.5, 2.6, .5), v3(x * 2.6, 2.2, z * 2), COLOR, "Grass") end end
elseif STYLE == "tree" then
    heart = part("Trunk", v3(2, 9, 2), v3(0, 4.5, 0), WOOD, "Wood")
    part("Leaves", v3(8, 6, 8), v3(0, 11, 0), COLOR, "Grass")
    part("Top", v3(5, 3, 5), v3(0, 15, 0), COLOR, "Grass")
elseif STYLE == "furnace" or STYLE == "oven" then
    heart = part("Body", v3(6, 6, 5), v3(0, 3, 0), if STYLE == "oven" then rgb(168, 92, 70) else STONE, "Brick")
    part("Fire", v3(3, 2.4, .3), v3(0, 2, 2.5), COLOR, "Neon")
    part("Chimney", v3(1.8, 4, 1.8), v3(1.4, 8, -1), INK, "Brick")
elseif STYLE == "bench" or STYLE == "counter" then
    heart = part("Top", v3(8, .6, 3.4), v3(0, 3.4, 0), COLOR, "WoodPlanks")
    part("Front", v3(7.4, 3.1, 2.8), v3(0, 1.55, 0), WOOD, "WoodPlanks")
    if STYLE == "counter" then
        for _, x in {-3.7, 3.7} do part("Pole", v3(.4, 7, .4), v3(x, 6.5, -1.4), WOOD, "Wood") end
        part("Roof", v3(9, .5, 5), v3(0, 10, 0), COLOR, "Fabric")
    else
        part("Tool", v3(2, .4, .6), v3(1.6, 3.9, 0), STONE, "Metal")
    end
elseif STYLE == "well" then
    heart = part("Ring", v3(6, 3, 6), v3(0, 1.5, 0), STONE, "Cobblestone")
    part("Water", v3(4.4, .2, 4.4), v3(0, 3.05, 0), COLOR, "Neon")
    for _, x in {-2.7, 2.7} do part("Post", v3(.5, 6, .5), v3(x, 6, 0), WOOD, "Wood") end
    part("Roof", v3(7, .6, 4), v3(0, 9.2, 0), WOOD, "WoodPlanks")
elseif STYLE == "machine" then
    heart = part("Body", v3(5, 8, 4), v3(0, 4, 0), COLOR, "Metal")
    part("Window", v3(3.6, 4, .2), v3(0, 5, 2.05), rgb(180, 230, 255), "Glass")
    part("Slot", v3(3, 1, .3), v3(0, 1.6, 2.05), INK, "Metal")
else
    part("Foot", v3(4, .6, 4), v3(0, .3, 0), INK, "Slate")
    part("Column", v3(2.4, 2.6, 2.4), v3(0, 1.9, 0), STONE, "Metal")
    heart = part("Knob", v3(1.8, .7, 1.8), v3(0, 3.5, 0), COLOR, "Neon")
end
if STYLE ~= "pad" then prompt(heart, TEXT, if LABEL ~= "" then "" else NAME, HOLD) end
finish(heart)
=== server
--use player
--if style=pad
--use rootof
--use gap
--end
--if needs
--use tell
--use pay
--end
--use happened
local TweenService = game:GetService("TweenService")
local ready = {}                                    -- when each player may use it again
local shape = heart.Size
local function use(player)
    if time() < (ready[player] or 0) then return end
    --if all
    local have = player:GetAttribute(NEEDS) or 0
    if have < AMOUNT then
        tell(player, `You need {NEEDS}`)
        return
    end
    player:SetAttribute(NEEDS, 0)
    player:SetAttribute(GIVES, (player:GetAttribute(GIVES) or 0) + (have - 1) * WORTH)     -- the last one is counted below
    --else
    --if needs
    if not pay(player) then return end
    --end
    --end
    ready[player] = time() + WAIT
    happened(player)
    TweenService:Create(heart, TweenInfo.new(.12, Enum.EasingStyle.Quad, Enum.EasingDirection.Out, 0, true), {Size = shape * Vector3.new(1, .8, 1)}):Play()
end
Players.PlayerRemoving:Connect(function(player) ready[player] = nil end)
--if style=pad
heart.Touched:Connect(function(hit)
    local player = playerOf(hit)
    if player and gap(player, heart) < 6 then use(player) end
end)
--else
heart.Prompt.Triggered:Connect(use)
--end
