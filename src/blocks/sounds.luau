-- sounds | a sound that goes on: wind, a hum, running water, or his own music, everywhere or only in one place or high up
-- has | in
-- kind | wind hum water music | wind | music needs his own Roblox sound id, nothing plays before he pastes it
-- where | everywhere place high | everywhere | place = within `width` studs of its spot, high = only for a player who is above `width` studs
-- width | 4..300 | 24 | studs
-- volume | 0.05..1 | 0.5 | how loud
-- fade | 0..30 | 1.5 | seconds to get loud and quiet
-- begins | once signal | once | signal = when a linked block sets it off
=== build
part("Spot", v3(1, 1, 1), v3(0, .5, 0), CREAM, nil, {Transparency = 1, CanCollide = false, CanTouch = false, CanQuery = false})
local group = make("SoundGroup", game.SoundService, {Name = if KIND == "music" then "Music" else NAME .. "Group"})
make("Sound", block, {Name = NAME, SoundId = LOOP_FILE, PlaybackSpeed = LOOP_SPEED, Looped = true, Volume = 0, SoundGroup = group})
=== client
local TweenService = game:GetService("TweenService")
local player = game:GetService("Players").LocalPlayer
local sound = block:WaitForChild(NAME)
local spot = block:WaitForChild("Spot")
local on = false
local function set(yes)
    if yes == on then return end
    on = yes
    if yes then sound:Play() end
    TweenService:Create(sound, TweenInfo.new(FADE), {Volume = if yes then VOLUME else 0}):Play()
    if not yes then task.delay(FADE, function() if not on then sound:Stop() end end) end
end
--if begins=signal
repeat task.wait(.2) until block:GetAttribute("On")
--end
while task.wait(.2) do
    local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
    if root then
        --if where=everywhere
        set(true)
        --end
        --if where=place
        set((root.Position - spot.Position).Magnitude <= WIDTH)
        --end
        --if where=high
        set(root.Position.Y - spot.Position.Y > WIDTH)
        --end
    end
end
=== server
--if begins=signal
block.Go.Event:Connect(function() block:SetAttribute("On", true) end)
--end
