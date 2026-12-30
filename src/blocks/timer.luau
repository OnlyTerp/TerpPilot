-- timer | a countdown or round clock at the top of the screen
-- has | in out react
-- also | Began | a round begins
-- text | text | Time | the word in front of the clock
-- seconds | 3..3600 | 60 | how long it runs
-- begins | once signal | once | once = by itself when the game starts, signal = when a linked block sets it off
-- again | yes no | no | yes = it starts over for the next round
-- pause | 0..120 | 5 | seconds between two rounds
-- warn | 0..600 | 10 | the clock changes colour when this many seconds are left, 0 = never
-- warncolor | color | red | that colour
-- beeps | yes no | no | a beep in each of the last `warn` seconds
=== build
screenLabel(NAME, UDim2.new(.5, 0, 0, 12), v2(.5, 0), UDim2.fromScale(.26, .08), TEXT)
if BEEPS then make("Sound", block, {Name = "Beep", SoundId = "rbxasset://sounds/electronicpingshort.wav", PlaybackSpeed = .8, Volume = .5}) end
block:SetAttribute("Left", SECONDS)
=== server
--if message
--use tell
--end
--use happened
local round = 0
local function run(player)
    round += 1
    local mine = round
    repeat
        block.Began:Fire(player)
        for left = SECONDS, 1, -1 do
            block:SetAttribute("Left", left)        -- every screen reads this
            --if beeps
            if left <= WARN then block.Beep:Play() end
            --end
            task.wait(1)
            if mine ~= round then return end        -- somebody started it anew
        end
        block:SetAttribute("Left", 0)
        happened(player)
        task.wait(PAUSE)
    until not AGAIN or mine ~= round
end
block.Go.Event:Connect(run)
--if begins=once
task.wait(1)                                        -- let the first player arrive
run()
--end
=== client
local line = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui"):WaitForChild(NAME .. "Gui"):WaitForChild(NAME)
local usual = line.TextColor3
local function show()
    local left = block:GetAttribute("Left") or 0
    line.Text = if left >= 60 then string.format("%s %d:%02d", TEXT, left // 60, left % 60) else `{TEXT} {left}`
    line.TextColor3 = if left <= WARN then WARNCOLOR else usual
end
block:GetAttributeChangedSignal("Left"):Connect(show)
show()
