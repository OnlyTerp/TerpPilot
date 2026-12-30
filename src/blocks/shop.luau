-- shop | stands with things to buy for the game's own coins, a price above each. Only play money, never Robux
-- has | look out react
-- items | goods | | what is sold, up to 6. Each: {"name": "Speed Potion", "price": 10, "does": "speed", "to": 24}. does: speed (studs a second), jump (studs high), heal, health (more in all), trail, item (gives the number called `item`, `to` of them), link (a linked block does it). `was`: the old price, shown crossed out for a sale
-- coins | item | Coins | the number he pays with
-- times | 1..100 | 100 | how often a player can buy each thing
=== build
local wide = #ITEMS * 7
local heart = part("Counter", v3(wide, .8, 3), v3(0, 3, 0), COLOR, "WoodPlanks")
part("Front", v3(wide - .6, 2.6, 2.4), v3(0, 1.3, 0), WOOD, "WoodPlanks")
for _, x in {-1, 1} do part("Pole", v3(.5, 11, .5), v3(x * (wide / 2 - .3), 5.5, -1.2), WOOD, "Wood") end
for i = 0, #ITEMS * 2 - 1 do part("Roof", v3(3.5, .4, 5), v3((i - #ITEMS + .5) * 3.5, 11.2, .2), if i % 2 == 0 then COLOR else CREAM, "Fabric") end
for i, item in ITEMS do
    local x = (i - (#ITEMS + 1) / 2) * 7
    local thing = part(NAME .. i, v3(1.8, 1.8, 1.8), v3(x, 4.4, 0), TINTS[i], "Glass")
    prompt(thing, "Buy", item.name)
    local line = caption(thing, "", 2.6, "Price")
    line.RichText = true
    line.Text = `{item.name}\n{if item.was then `<s>{item.was}</s> ` else ""}{item.price} {COINS}`
    line.Parent.Size = UDim2.fromOffset(150, 54)
end
caption(heart, if LABEL ~= "" then LABEL else "Pretend shop - play coins only", 10, "Title")
LABEL = ""
finish(heart)
=== server
--use player
--use rootof
--use tell
--use happened
local ITEMS_BOUGHT = {}                             -- what each player has, so that it lasts after he dies
local function apply(player, item)
    local root = rootOf(player)
    local human = root and player.Character:FindFirstChildOfClass("Humanoid")
    if not human then return end
    if item.does == "speed" then human.WalkSpeed = item.to
    elseif item.does == "jump" then
        human.UseJumpPower = false
        human.JumpHeight = item.to
    elseif item.does == "health" then
        human.MaxHealth = item.to
        human.Health = item.to
    elseif item.does == "heal" then human.Health = math.min(human.MaxHealth, human.Health + item.to)
    elseif item.does == "trail" and not root:FindFirstChild("Shine") then
        local shine = Instance.new("ParticleEmitter")
        shine.Name = "Shine"
        shine.Texture = "rbxasset://textures/particles/sparkles_main.dds"
        shine.Rate = 14
        shine.Parent = root
    end
end
local function buy(player, i)
    local item, had = ITEMS[i], ITEMS_BOUGHT[player] or {}
    if (had[i] or 0) >= TIMES then return tell(player, "You have it already") end
    local coins = player:GetAttribute(COINS) or 0
    if coins < item.price then return tell(player, `You need {item.price} {COINS}`) end
    player:SetAttribute(COINS, coins - item.price)
    had[i] = (had[i] or 0) + 1
    ITEMS_BOUGHT[player] = had
    if item.does == "item" then player:SetAttribute(item.item, (player:GetAttribute(item.item) or 0) + item.to) else apply(player, item) end
    tell(player, `You bought {item.name}`)
    block:SetAttribute("Last", i)
    happened(player)
end
for i in ITEMS do block[NAME .. i].Prompt.Triggered:Connect(function(player) buy(player, i) end) end
local function join(player)
    player.CharacterAdded:Connect(function(body)
        body:WaitForChild("Humanoid")
        task.wait(.1)
        for i in ITEMS_BOUGHT[player] or {} do if ITEMS[i].does ~= "heal" then apply(player, ITEMS[i]) end end
    end)
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
Players.PlayerRemoving:Connect(function(player) ITEMS_BOUGHT[player] = nil end)
