-- Looks at the open place before a build: is it local, what is in it, where is room. Changes nothing.
local json = game:GetService('HttpService')
if game:GetService('RunService'):IsRunning() then return 'TP:playing' end
local scripts, taken, middle = 0, {}, true
for _, name in q.services do
    for _, x in game:GetService(name):GetDescendants() do
        if x:IsA('LuaSourceContainer') then
            local ours = false
            for _, n in q.ours do if x:FindFirstAncestor(n) then ours = true end end
            if not ours then scripts += 1 end
        end
    end
end
for _, x in workspace:GetChildren() do table.insert(taken, x.Name) end
local plate = workspace:FindFirstChild('Baseplate')
local skip = OverlapParams.new()
skip.FilterDescendantsInstances = {plate, workspace.Terrain}
local step, edge = math.max(100, q.reach * 2 + 20), q.reach + 10
local function free(x, y, z)                    -- as much as the build needs, with nothing in it but a spawn pad
    for _, p in workspace:GetPartBoundsInBox(CFrame.new(x, y + 20.5, z), Vector3.new(q.reach * 2, 40, q.reach * 2), skip) do
        if not (p:IsA('SpawnLocation') and x == 0 and z == 0) then return false end
    end
    return true
end
local origin
if plate and plate:IsA('BasePart') then
    local top = plate.Position.Y + plate.Size.Y / 2
    if free(0, top, 0) and math.abs(top) < .1 then origin = {0, 0, 0} else
        middle = false
        for ring = 1, 8 do
            for x = -ring, ring do
                for z = -ring, ring do
                    if not origin and math.max(math.abs(x), math.abs(z)) == ring and math.abs(x * step - plate.Position.X) < plate.Size.X / 2 - edge and math.abs(z * step - plate.Position.Z) < plate.Size.Z / 2 - edge and free(x * step, top, z * step) then
                        origin = {x * step, top, z * step}
                    end
                end
            end
        end
    end
end
return 'TP:place:' .. json:JSONEncode({alone = game.PlaceId == 0 and game.GameId == 0 and scripts == 0, scripts = scripts, taken = taken, origin = origin or false})
