-- sky | day and night, fog, the colour of the light, the size of the moon
-- has | in out react
-- also | Dawn | the sun comes up
-- minutes | 0..240 | 10 | how long a whole day with its night takes, 0 = the time stands still
-- hour | 0..24 | 12 | the time of day it begins with. 0 is midnight
-- fog | 0..2000 | 0 | how many studs one can see, 0 = no fog
-- tint | paint | none | a colour over everything
-- moon | 5..60 | 11 | size of the moon, 11 is usual
-- begins | once signal | once | signal = tint, fog and hour only change when a linked block sets it off, and change back the next time
=== build
if BEGINS == "once" then
    game.Lighting.ClockTime = HOUR % 24
    if FOG > 0 then game.Lighting.FogEnd, game.Lighting.FogColor = FOG, rgb(190, 200, 212) end
end
if MOON ~= 11 then make("Sky", game.Lighting, {Name = NAME .. "Moon", MoonAngularSize = MOON}) end
if TINT then make("ColorCorrectionEffect", game.Lighting, {Name = NAME .. "Tint", TintColor = if BEGINS == "once" then TINT else rgb(255, 255, 255)}) end
=== server
--if message
--use tell
--end
--use happened
local Lighting = game:GetService("Lighting")
--if begins=signal
local TweenService = game:GetService("TweenService")
local changed = false
local before = {hour = Lighting.ClockTime, fog = Lighting.FogEnd}
block.Go.Event:Connect(function(player)
    changed = not changed
    --if tint
    TweenService:Create(Lighting[NAME .. "Tint"], TweenInfo.new(.5), {TintColor = if changed then TINT else Color3.new(1, 1, 1)}):Play()
    --end
    --if fog
    TweenService:Create(Lighting, TweenInfo.new(.5), {FogEnd = if changed then FOG else before.fog}):Play()
    --end
    --if hour!=12
    Lighting.ClockTime = if changed then HOUR % 24 else before.hour
    --end
    happened(player)
end)
--end
--if minutes
local dark = Lighting.ClockTime < 6 or Lighting.ClockTime >= 18
while true do
    local dt = task.wait(.1)
    Lighting.ClockTime = (Lighting.ClockTime + dt * 24 / (MINUTES * 60)) % 24
    local now = Lighting.ClockTime < 6 or Lighting.ClockTime >= 18
    if now ~= dark then
        dark = now
        if dark then happened(nil) else block.Dawn:Fire(nil) end
    end
end
--end
