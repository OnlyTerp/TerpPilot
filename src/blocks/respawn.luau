-- respawn | what happens between dying and coming back: a countdown on the screen, fading to black, how long it takes
-- has | out
-- seconds | 1..60 | 5 | until he is back
-- shows | yes no | yes | the seconds are counted down on the screen
-- dark | yes no | no | the screen fades to black and back
-- text | text | Back in | the words in front of the seconds
=== build
game.Players.RespawnTime = SECONDS
if SHOWS then screenLabel(NAME, UDim2.fromScale(.5, .4), v2(.5, 0), UDim2.fromScale(.4, .1), TEXT).Visible = false end
=== server
--use player
--if dark
--use tell
--end
local function join(player)
    player.CharacterAdded:Connect(function(body)
        body:WaitForChild("Humanoid").Died:Once(function()
            block.Did:Fire(player)
            --if dark
            task.wait(math.max(0, SECONDS - 1))
            shared.Screen:FireClient(player, "fade", .8)
            --end
        end)
    end)
end
Players.PlayerAdded:Connect(join)
for _, player in Players:GetPlayers() do join(player) end
=== client
--if shows
local player = game:GetService("Players").LocalPlayer
local line = player:WaitForChild("PlayerGui"):WaitForChild(NAME .. "Gui"):WaitForChild(NAME)
local function watch(body)
    line.Visible = false
    body:WaitForChild("Humanoid").Died:Connect(function()
        line.Visible = true
        for left = SECONDS, 1, -1 do
            line.Text = `{TEXT} {left}`
            task.wait(1)
        end
    end)
end
player.CharacterAdded:Connect(watch)
if player.Character then watch(player.Character) end
--end
