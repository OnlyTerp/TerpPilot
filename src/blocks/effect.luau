-- effect | what is seen and heard at a place when a linked block sets it off: sound, sparks, smoke, a flash, an explosion that hurts nobody, a shaking camera, fading to black, a message
-- has | look in out react
-- flash | yes no | no | a bright light for a moment
-- blast | yes no | no | a harmless explosion
-- dark | 0..10 | 0 | the screen fades to black for this many seconds and back
-- every | 0..600 | 0 | it also happens by itself every so many seconds, like a rumbling volcano
=== build
local heart = part("Spot", v3(1, 1, 1), v3(0, 3, 0), COLOR, "Neon", {Transparency = 1, CanCollide = false, CanTouch = false, CanQuery = false})
if FLASH then make("PointLight", heart, {Name = "Flash", Color = COLOR, Range = 40, Brightness = 8, Enabled = false}) end
finish(heart)
=== server
--if message|dark
--use tell
--end
--use happened
local function go(player)
    happened(player)
    --if dark
    if player then shared.Screen:FireClient(player, "fade", DARK) else shared.Screen:FireAllClients("fade", DARK) end
    --end
    --if blast
    local bang = Instance.new("Explosion")
    bang.BlastPressure = 0                          -- only to look at
    bang.DestroyJointRadiusPercent = 0
    bang.Position = heart.Position
    bang.Parent = block
    --end
    --if flash
    heart.Flash.Enabled = true
    task.wait(.25)
    heart.Flash.Enabled = false
    --end
end
block.Go.Event:Connect(go)
--if every
while true do
    task.wait(EVERY)
    go(nil)
end
--end
