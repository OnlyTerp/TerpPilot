-- chest | a treasure chest, crate or present whose lid opens and gives something
-- has | look in out gate react reward
-- style | chest crate present | chest | what it looks like
-- opens | use near signal | use | near = when a player walks up
-- slow | 0.2..10 | 0.8 | seconds the lid takes
-- again | 0..86400 | 0 | seconds until the same player gets something again, 0 = once for each player
=== build
local wall = if STYLE == "present" then "Fabric" else "WoodPlanks"
local heart = part("Body", v3(5, 2.6, 3.4), v3(0, 1.3, 0), COLOR, wall)
local lid = part("Lid", v3(5.2, 1, 3.6), v3(0, 3.1, 0), COLOR, wall)
for _, x in {-1.7, 1.7} do part("Band", v3(.4, 2.7, 3.6), v3(x, 1.3, 0), INK, "Metal") end
part("Lock", v3(.8, .9, .3), v3(0, 2.4, 1.85), rgb(255, 206, 84), "Metal")
part("Inside", v3(4.4, .3, 2.8), v3(0, 2.62, 0), rgb(255, 206, 84), "Neon", {CanCollide = false})
if STYLE == "present" then part("Ribbon", v3(.7, .2, 3.7), v3(0, 3.65, 0), CREAM, "Fabric") end
if OPENS == "use" then prompt(heart, "Open", "") end
finish(heart)
=== server
--use player
--if opens=near
--use rootof
--use gap
--end
--if needs|message
--use tell
--end
--if needs
--use pay
--end
--use happened
local TweenService = game:GetService("TweenService")
local lid = block.Lid
local shut = lid.CFrame
local wide = lid.Size.Z / 2
local open = shut * CFrame.new(0, 0, -wide) * CFrame.Angles(math.rad(100), 0, 0) * CFrame.new(0, 0, wide)
local ready, moves = {}, 0
local function setOff(player)
    if player then
        if time() < (ready[player] or 0) then return end
        --if needs
        if not pay(player) then return end
        --end
        ready[player] = if AGAIN == 0 then math.huge else time() + AGAIN
    end
    moves += 1
    local mine = moves
    TweenService:Create(lid, TweenInfo.new(SLOW, Enum.EasingStyle.Sine), {CFrame = open}):Play()
    happened(player)
    task.wait(SLOW + 3)
    if mine == moves then TweenService:Create(lid, TweenInfo.new(.6), {CFrame = shut}):Play() end
end
Players.PlayerRemoving:Connect(function(player) ready[player] = nil end)
block.Go.Event:Connect(setOff)
--if opens=use
heart.Prompt.Triggered:Connect(setOff)
--end
--if opens=near
while task.wait(.2) do
    for _, player in Players:GetPlayers() do
        if gap(player, heart) <= 8 and time() >= (ready[player] or 0) then task.spawn(setOff, player) end
    end
end
--end
