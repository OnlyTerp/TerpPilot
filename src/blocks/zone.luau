-- zone | an area that notices players who walk into it: a secret spot, a goal or finish line, a place where something begins
-- has | look out react reward
-- style | hidden pad ring arch finish | ring | hidden = nobody sees it, finish = a chequered gate
-- width | 4..60 | 12 | studs
-- every | 0..60 | 0 | it happens again after this many seconds while he stays inside, 0 = once each time he walks in
-- once | yes no | no | yes = only once for each player
-- players | 1..12 | 1 | this many players have to be inside at the same time
=== build
local heart = ghost("Area", v3(WIDTH, 9, WIDTH), v3(0, 4.5, 0))
if STYLE == "pad" then
    part("Floor", v3(WIDTH, .3, WIDTH), v3(0, .15, 0), COLOR, "Neon", {CanCollide = false})
elseif STYLE == "ring" then
    for i = 0, 11 do
        local turn = CFrame.Angles(0, math.rad(i * 30), 0)
        make("Part", block, {Name = "Ring", Size = v3(WIDTH * .27, .4, .7), CFrame = turn * cf(0, .2, WIDTH / 2), Color = COLOR, Material = "Neon", CanCollide = false})
    end
elseif STYLE == "arch" or STYLE == "finish" then
    for _, x in {-1, 1} do part("Post", v3(1.2, 11, 1.2), v3(x * (WIDTH / 2 + .6), 5.5, 0), INK, "Metal") end
    part("Beam", v3(WIDTH + 2.4, 2, 1.2), v3(0, 11.5, 0), COLOR, "SmoothPlastic")
    if STYLE == "finish" then
        for i = 0, 7 do part("Tile", v3(WIDTH / 8, .2, 2), v3((i - 3.5) * WIDTH / 8, .1, 0), if i % 2 == 0 then CREAM else INK, nil, {CanCollide = false}) end
        caption(heart, "Finish", 8, "Word")
    end
end
finish(heart)
=== server
--use player
--use rootof
--use gap
--if message
--use tell
--end
--use happened
local inside, since, had = {}, {}, {}
--if players!=1
local together = false
--end
while task.wait(.15) do
    local count = 0
    for _, player in Players:GetPlayers() do
        local now = gap(player, heart) == 0
        if not now then inside[player] = nil end
        if now then count += 1 end
    end
    --if players!=1
    -- Together: it happens once when enough of them are in it
    if count < PLAYERS then together = false
    elseif not together or EVERY > 0 and time() - together >= EVERY then
        together = time()
        for _, player in Players:GetPlayers() do
            if gap(player, heart) == 0 then happened(player) break end
        end
    end
    --else
    for _, player in Players:GetPlayers() do
        if gap(player, heart) == 0 and not (ONCE and had[player]) then
            if not inside[player] or EVERY > 0 and time() - since[player] >= EVERY then
                inside[player], since[player], had[player] = true, time(), true
                happened(player)
            end
        end
    end
    --end
end
