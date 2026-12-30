-- Every piece runs on the server. No client requests for awards, checkpoint numbers, prices or saves.
local players = game:GetService('Players')
local profile = require(game:GetService('ServerScriptService').PilotProgress.Profiles)
local notice = game:GetService('ReplicatedStorage').PilotProgress.Notice
local root = workspace[script.Parent.Name]
local function bind(part, fn)
    local last = {}
    local function trigger(player)
        local character = player and player.Character
        local foot = character and character:FindFirstChild('HumanoidRootPart')
        local human = character and character:FindFirstChildOfClass('Humanoid')
        local data = player and profile.get(player)
        if not data or not foot or not human or human.Health <= 0 then return end
        local offset = part.CFrame:PointToObjectSpace(foot.Position)
        local half = part.Size / 2
        if math.abs(offset.X) > half.X+7 or math.abs(offset.Z) > half.Z+7 or math.abs(offset.Y) > half.Y+6 then return end
        if time() < (last[player] or 0) then return end
        last[player] = time() + .45
        fn(player,data,human)
        profile.publish(player)
    end
    local prompt = part:FindFirstChildOfClass('ProximityPrompt')
    if prompt then prompt.Triggered:Connect(trigger)
    else part.Touched:Connect(function(hit) trigger(players:GetPlayerFromCharacter(hit.Parent)) end) end
    players.PlayerRemoving:Connect(function(player) last[player]=nil end)
end
-- piece Course
profile.character(function(p,c)
    p:SetAttribute('Step',0)
    p:SetAttribute('Since',time())
end)
for i=1,spec.count do
    bind(root['Pad'..i],function(p,data)
        if i == 1 and p:GetAttribute('Step') == spec.count then
            data.Stage = 0
            p:SetAttribute('Step',0)
            p:SetAttribute('Since',time())
        end
        if p:GetAttribute('Step') ~= i-1 then return end
        p:SetAttribute('Step',i)
        if i == spec.count then
            data.Wins += 1
            data.Stage = 0
            data.Coins += spec.reward
            local elapsed = math.max(1,math.ceil((time() - p:GetAttribute('Since'))*10))
            if spec.timed and (data.Best==0 or elapsed<data.Best) then data.Best=elapsed end
            notice:FireClient(p,'Finished' .. (if spec.timed then ' in '..(elapsed/10)..'s' else '') .. ' - return to start')
        end
    end)
end
-- piece Checkpoints
local function save(p,i)
    local data = profile.get(p)
    if data and data.Stage ~= i and root:FindFirstChild('Flag'..i) then
        data.Stage = i
        profile.publish(p)
        notice:FireClient(p,'Checkpoint '..i)
    end
end
for _, i in spec.stages do
    bind(root['Flag'..i],function(p)
        task.delay(.08,function()
            if p:GetAttribute('Step') == i then save(p,i) end
        end)
    end)
end
profile.character(function(p,c)
    local data = profile.get(p)
    local flag = data and root:FindFirstChild('Flag'..data.Stage)
    if not flag or not c:WaitForChild('HumanoidRootPart',5) then return end
    task.wait(.12)
    if p.Character == c then
        c:PivotTo(flag.CFrame+Vector3.new(0,3.2,0))
        p:SetAttribute('Step',data.Stage)
    end
end)
-- piece Lava
bind(root.Lava,function(p,data,human) human.Health = 0 end)
-- piece Pickups
for i=1,spec.count do
    local item = root['Pickup'..i]
    local ready = {}
    players.PlayerRemoving:Connect(function(p) ready[p]=nil end)
    bind(item,function(p,data)
        if time() < (ready[p] or 0) then return end
        ready[p] = time()+4
        local amount = p:GetAttribute('Multiplier') or 1
        if spec.sell then data.Stock += amount else data.Coins += amount end
        local text = '+'..amount..' '..spec.item
        if spec.goal>0 then
            data.Collected += 1
            if data.Collected>=spec.goal then data.Wins += 1 data.Collected=0 text='You win' end
        end
        notice:FireClient(p,text,item)
    end)
end
-- piece Market
bind(root.Market,function(p,data)
    if data.Stock == 0 then notice:FireClient(p,'Nothing to sell yet') return end
    notice:FireClient(p,'Sold for '..data.Stock..' coins')
    data.Coins += data.Stock
    data.Stock = 0
end)
-- piece Factory
if not spec.auto then
    bind(root.Collector,function(p,data)
        local bank = p:GetAttribute('Bank') or 0
        p:SetAttribute('Bank',0)
        data.Coins += bank
        notice:FireClient(p,'Collected '..bank..' coins')
    end)
end
local start = root.Crate.Position
local tween = game:GetService('TweenService'):Create(root.Crate,TweenInfo.new(1,Enum.EasingStyle.Linear,Enum.EasingDirection.In,-1),{Position=start+Vector3.new(0,-2,2)})
tween:Play()
while true do
    task.wait(1)
    for _, p in players:GetPlayers() do
        local data = profile.get(p)
        if data then
            local amount = p:GetAttribute('Multiplier') or 1
            if spec.auto then data.Coins += amount profile.publish(p)
            else p:SetAttribute('Bank',math.min(10000,(p:GetAttribute('Bank') or 0)+amount)) end
        end
    end
end
-- piece Shop
local function apply(p,c)
    local data = profile.get(p)
    if not data then return end
    local level = data.Level
    if spec.boost == 'yield' then p:SetAttribute('Multiplier',1+level) return end
    local h = c:WaitForChild('Humanoid',5)
    if not h or level == 0 then return end
    if spec.boost == 'speed' then h.WalkSpeed = 16+level*2
    elseif spec.boost == 'jump' then h.UseJumpPower=false h.JumpHeight=7.2+level*2
    else
        local foot = c:WaitForChild('HumanoidRootPart',5)
        if not foot then return end
        local trail = foot:FindFirstChild('Shine') or Instance.new('ParticleEmitter')
        trail.Name='Shine'
        trail.Texture='rbxasset://textures/particles/sparkles_main.dds'
        trail.Rate=level*5
        trail.Parent=foot
    end
end
profile.character(apply)
bind(root.Shop,function(p,data)
    local price = data.Level+1
    if price>spec.levels then notice:FireClient(p,'Fully upgraded') return end
    if data.Coins<price then notice:FireClient(p,'Need '..price..' play coins') return end
    data.Coins -= price
    data.Level += 1
    apply(p,p.Character)
    notice:FireClient(p,'Upgraded '..spec.boost..' to '..data.Level)
end)
-- piece Board
local function refresh()
    local rows = {}
    for _, p in players:GetPlayers() do
        local data = profile.get(p)
        if data then table.insert(rows,{name=p.Name,score=if spec.kind=='obby' then data.Wins else data.Coins}) end
    end
    table.sort(rows,function(a,b) return a.score>b.score end)
    local lines = {if spec.kind=='obby' then 'Wins' else 'Coins'}
    for i=1,math.min(#rows,4) do table.insert(lines,rows[i].name..'  '..rows[i].score) end
    root.Scores.Ranking.Rows.Text = table.concat(lines,'\n')
end
profile.each(function(p)
    local folder = Instance.new('Folder')
    folder.Name = 'leaderstats'
    folder.Parent = p
    for _,name in {'Coins','Wins','Level'} do
        local value = Instance.new('IntValue')
        value.Name = name
        value.Value = p:GetAttribute(name)
        value.Parent = folder
        p:GetAttributeChangedSignal(name):Connect(function() value.Value=p:GetAttribute(name) refresh() end)
    end
    refresh()
end)
players.PlayerRemoving:Connect(function() task.delay(.2,refresh) end)
