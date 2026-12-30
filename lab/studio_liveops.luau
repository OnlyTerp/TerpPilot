-- A synthetic Edit place for Lune. No user code, files, sounds or Roblox services.
local luau = require('@lune/luau')
local serde = require('@lune/serde')
local stdio = require('@lune/stdio')
local function decode(s) return serde.decode('json',s) end
local function encode(v) return serde.encode('json',v) end
local q = decode(stdio.readLine())
local world, objects, scripts = {}, {}, {}
local function signal()
    local listeners = {}
    return {Connect=function(_,f) table.insert(listeners,f) end, Fire=function(_,...) for _,f in listeners do f(...) end end}
end
local function add(parent, kind, name, source)
    local o = {Parent=parent, ClassName=kind, Name=name, Source=source, Enabled=true, RunContext='Legacy', attrs={}, tags={}}
    local path = if parent then parent:GetFullName()..'.'..name else name
    local id = 'i'..tostring(#objects+1)
    table.insert(objects,o)
    if parent then parent[name]=o else world[name]=o end
    function o:GetDebugId() return id end
    function o:GetFullName() return path end
    function o:IsA(k) return k==kind or k=='LuaSourceContainer' and source~=nil or k=='GuiButton' and kind=='TextButton' end
    function o:IsDescendantOf(a) return parent~=nil and (a==parent or parent:IsDescendantOf(a)) end
    function o:GetTags() return self.tags end
    function o:GetAttribute(k) return self.attrs[k] end
    function o:SetAttribute(k,v) self.attrs[k]=v end
    function o:FindFirstChild(k) return self[k] end
    function o:FindFirstChildOfClass(k) for _,x in objects do if x.Parent==self and x.ClassName==k then return x end end end
    function o:GetDescendants() local out={} for _,x in objects do if x:IsDescendantOf(self) then table.insert(out,x) end end return out end
    if source then
        scripts[path]=o
        o.Source=q.edits[path] or source
        if path==q.stale then o.Source..='\n-- concurrent edit' end
    end
    return o
end
local ws=add(nil,'Workspace','Workspace')
local ss=add(nil,'ServerScriptService','ServerScriptService')
local rs=add(nil,'ReplicatedStorage','ReplicatedStorage')
local ui=add(nil,'StarterGui','StarterGui')
local sound=add(nil,'SoundService','SoundService')
local packages=add(rs,'Folder','Packages')
add(packages,'PackageLink','PackageLink')
local combat=add(ss,'Folder','Combat')
local hud=add(ui,'ScreenGui','Storefront')
local rounds=add(ss,'Folder','Rounds')
local client=add(add(nil,'StarterPlayer','StarterPlayer'),'StarterPlayerScripts','StarterPlayerScripts')
local data=add(ss,'Folder','Data')
local store=add(data,'ModuleScript','Profiles',[[return {Default = {Copper = 0, Gems = 0}}]])
add(rs,'ModuleScript','Currency',[[return {LegacyCoinName = "Copper", Currency = "Gems"}]])
add(hud,'LocalScript','Balance',[[script.Parent:SetAttribute("Label", "Copper")]])
add(ss,'ModuleScript','EventSchedule',[[return {
    Festival = {StartUTC = 1440, EndUTC = 2880},
}]])
add(ss,'Script','Events',[[local events = require(script.Parent.EventSchedule)
local now = os.date("!*t")
local minute = ((now.wday + 5) % 7 * 24 + now.hour) * 60 + now.min
for name, times in events do
    workspace:SetAttribute(name, minute >= times.StartUTC and minute < times.EndUTC)
end]])
add(combat,'ModuleScript','BossRoster',[[return {
    Golem = {Template = "Golem", Health = 500},
    Warden = {Template = "Warden", Health = 200},
}]])
add(ss,'ModuleScript','TradeHistory',[[local completed = {}
return function(tradeId, inventory, item)
    if completed[tradeId] then return end
    table.insert(inventory, item)
    completed[tradeId] = true
end]])
add(data,'ModuleScript','PetProfiles',[[return function(saved)
    if saved then
        return saved.Inventory.Pets
    end
    return {}
end]])
add(ss,'ModuleScript','PetFollow',[[return function(pets)
    for _,pet in pets do
        for _,part in workspace:GetDescendants() do
            if part.Name == pet.Target then pet:Follow(part) end
        end
    end
end]])
add(hud,'ModuleScript','ShopLayout',[[return {
    MobileRightInset = 0,
    DesktopRightInset = 30,
}]])
add(hud,'LocalScript','Position',[[local layout = require(script.Parent.ShopLayout)
local small = workspace.CurrentCamera.ViewportSize.X < 600
local inset = if small then layout.MobileRightInset else layout.DesktopRightInset
script.Parent.ShopButton.Position = UDim2.new(1, -inset, 0.5, 0)]])
ws.CurrentCamera={ViewportSize={X=q.width or 390}}
local bosses=add(ws,'Folder','Enemies')
for _,name in {'Golem','Warden'} do
    local model=add(bosses,'Model',name)
    model.tags=if name=='Golem' then {'Boss'} else {'Elite'}
    local humanoid=add(model,'Humanoid','Humanoid')
    humanoid.HealthDisplayType='AlwaysOff'
    humanoid.Health=if name=='Golem' then 500 else 200
    humanoid.MaxHealth=humanoid.Health
    local server=add(combat,'Script',name..'Controller',([[local boss = workspace.Enemies.%s
local humanoid = boss.Humanoid
humanoid.MaxHealth = %d
humanoid.Health = humanoid.MaxHealth
humanoid.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
local damage = 30
boss:SetAttribute("Damage", damage)]]):format(name,if name=='Golem' then 500 else 200))
    server.tags=model.tags
end
add(combat,'Script','SpawnBosses',[[local enemies = workspace.Enemies
for name,config in require(script.Parent.BossRoster) do
    if not enemies:FindFirstChild(name) then
        local boss = enemies[config.Template]:Clone()
        boss.Name = name
        boss.Humanoid.MaxHealth = config.Health
        boss.Humanoid.Health = config.Health
        boss.Parent = enemies
    end
end]])
for _,template in {bosses.Golem,bosses.Warden} do
    function template:Clone()
        local copy = {}
        local h = {Health=self.Humanoid.Health,MaxHealth=self.Humanoid.MaxHealth}
        copy.Humanoid=h
        return setmetatable(copy,{__newindex=function(t,k,v)
            if k=='Parent' then
                local o=add(v,'Model',t.Name)
                local hum=add(o,'Humanoid','Humanoid')
                hum.Health=h.Health; hum.MaxHealth=h.MaxHealth
                hum.HealthDisplayType=template.Humanoid.HealthDisplayType
                o.tags=table.clone(template.tags)
            else rawset(t,k,v) end
        end})
    end
end
for _,name in {'Shop','Inventory','Map','Settings','Rewards'} do
    local button=add(hud,'TextButton',name..'Button')
    button.Active=true; button.Visible=true; button.ZIndex=2; button.Text=name
    button.MouseButton1Down=signal(); button.Activated=signal()
    add(button,'LocalScript','Input',[[local button = script.Parent
button.MouseButton1Down:Connect(function()
    button:SetAttribute("Open", true)
end)]])
end
if q.duplicate then
    local other=add(add(ui,'ScreenGui','Copy'),'TextButton','ShopButton')
    other.Active=true; other.Visible=true; other.Text='Shop'
    add(other,'LocalScript','Input',hud.ShopButton.Input.Source)
end
local remotes=add(rs,'Folder','Remotes')
for _,name in {'ReadyUp','LoadoutChanged','QuestClaim'} do
    add(remotes,'RemoteEvent',name)
    add(client,'LocalScript',name..'View',('local r = game:GetService("ReplicatedStorage").Remotes.%s\nr.OnClientEvent:Connect(function(state) script:SetAttribute("Updated", state) end)'):format(name))
    add(ss,'Script',name..'Handler',('local r = game:GetService("ReplicatedStorage").Remotes.%s\nr:FireAllClients(true)'):format(name))
end
for _,name in {'StormWall','SafeSpawn'} do
    local part=add(ws,'Part',name..'Part'); part.tags={name}
    add(ss,'Script',name..'Check',('local walls = game:GetService("CollectionService"):GetTagged("%s")'):format(name))
    add(client,'LocalScript',name..'View',('local all = game:GetService("CollectionService"):GetInstanceAddedSignal("%s")'):format(name))
end
add(rounds,'Script','RoundManager',[[local players = game:GetService("Players")
local alive = {}
players.PlayerAdded:Connect(function(player)
    alive[player] = true
    if #players:GetPlayers() >= 2 then workspace:SetAttribute("RoundState", "Active") end
    player.CharacterAdded:Connect(function(character)
        character.Humanoid.Died:Connect(function()
            alive[player] = nil
            if next(alive) == nil then workspace:SetAttribute("RoundState", "Ended") end
        end)
    end)
end)]])
add(rounds,'ModuleScript','MatchTiming',[[return {
    Intermission = 20,
    Warmup = 15,
    RoundDuration = 180,
}]])
add(rounds,'Script','MatchClock',[[local settings = require(script.Parent.MatchTiming)
workspace:SetAttribute("Intermission", settings.Intermission)
workspace:SetAttribute("Warmup", settings.Warmup)
workspace:SetAttribute("RoundDuration", settings.RoundDuration)]])
add(ss,'ModuleScript','DailyQuests',[[return {
    {Goal = "Wins", Target = 2},
    {Goal = "KOs", Target = 10},
}]])
add(ss,'Script','DailyRotation',[[for _,quest in require(script.Parent.DailyQuests) do
    workspace:SetAttribute(quest.Goal, quest.Target)
end]])
for _,name in {'Lobby','Arena'} do
    add(sound,'AudioPlayer',name..'Music')
    add(ss,'Script',name..'Music',('local music = game:GetService("SoundService").%sMusic\nmusic.Asset = "rbxassetid://100000"\nmusic.Volume = 0.6'):format(name))
end
add(packages,'ModuleScript','DailyQuests',ss.DailyQuests.Source)
local total=0
for _ in scripts do total+=1 end
for i=total+1,(q.size or 300) do
    local folders={packages,combat,rounds,rs,ss,client,hud}
    local family=({'Drops','Telemetry','Ladders','Vehicles','Cosmetics','Tutorial','Spawns'})[i%7+1]
    local folder=folders[i%7+1]
    local group=folder[family] or add(folder,'Folder',family)
    add(group,'ModuleScript',family..i,('local stats = {}\nstats[%d] = {Rate = 12, Enabled = true}\nreturn stats'):format(i))
end
local run,log,reads,written={}, {}, {}, {}
local game={GameId=q.published and 12 or 0,PlaceId=q.published and 34 or 0}
function game:GetDescendants() return objects end
function game:FindFirstChildOfClass(k) return world[k] end
function game:GetService(k) return assert(world[k],k) end
world.HttpService={JSONEncode=function(_,v)return encode(v)end, JSONDecode=function(_,v)return decode(v)end}
world.Selection={Get=function()return {} end}
world.RunService={IsRunning=function()return q.playing end,IsServer=function()return q.model=='Server' end}
world.LogService={GetLogHistory=function()return q.red and {{messageType='error'}} or {} end}
local clients = {}
world.Players={PlayerAdded=signal(),PlayerRemoving=signal(),GetPlayers=function()return clients end}
local function join()
    local player={CharacterAdded=signal(),Character={Humanoid={Died=signal()}}}
    table.insert(clients,player)
    world.Players.PlayerAdded:Fire(player)
    player.CharacterAdded:Fire(player.Character)
end
world.StudioTestService={EditModeActive=not q.playing,ExecuteMultiplayerTestAsync=function(_,n,token)assert(n==2);q.token=token end,GetTestArgs=function()return q.token end}
world.CollectionService={GetTagged=function(_,name) local items={} for _,o in objects do if table.find(o.tags,name) then table.insert(items,o) end end return items end,GetInstanceAddedSignal=function()return signal() end}
world.ScriptEditorService={GetEditorSource=function(_,o) reads[o:GetFullName()]=true; return o.Source end,
    UpdateSourceAsync=function(_,o,f)
        assert(not q.playing and o~=store and not o:IsDescendantOf(packages))
        local new=f(o.Source)
        if new then o.Source=new; written[o:GetFullName()]=new end
        if q.drift then combat.GolemController.Source..='\\n-- concurrent change' end
    end}
local enum={RunContext={Server='Server',Legacy='Legacy'},FinishRecordingOperation={Commit='commit',Cancel='cancel'},MessageType={MessageError='error',MessageWarning='warn'},HumanoidHealthDisplayType={AlwaysOn='AlwaysOn',AlwaysOff='AlwaysOff'}}
local history=q.history
world.ChangeHistoryService={TryBeginRecording=function(_,mark)assert(not q.playing);return mark end,
    FinishRecording=function(_,mark,op)if op=='commit' then table.insert(history,{mark=mark,before=table.clone(q.edits)}) else written={} end end,
    GetCanUndo=function() return #history>0,history[#history] and history[#history].mark end,
    Undo=function()local old=table.remove(history);q.edits=old.before;q.redo=old.mark end,
    GetCanRedo=function()return q.redo~=nil,q.redo end}
local env={game=game,workspace=ws,Enum=enum,table=table,math=math,string=string,type=type,typeof=typeof,tostring=tostring,tonumber=tonumber,next=next,ipairs=ipairs,pairs=pairs,assert=assert,pcall=pcall,error=error,
    task={spawn=function(f) f() end,wait=function()end},print=function(v)table.insert(log,v)end}
env.os={date=function(fmt)
    assert(fmt=="!*t")
    local t=q.minute or 0
    return {wday=(math.floor(t/1440)+1)%7+1,hour=math.floor(t/60)%24,min=t%60}
end}
env.UDim2={new=function(...)return {...}end}
local function play(o)
    local scope=table.clone(env); scope.script=o; scope.require=play
    return luau.load(o.Source,{injectGlobals=false,environment=scope,debugName=o:GetFullName()})()
end
local result
if q.code then
    if q.model=='Server' then
        play(rounds.RoundManager)
        play(combat.SpawnBosses)
        join()
        if q.token then join() end
        -- Drive the place's actual handlers. A disconnect, unlike a death,
        -- leaves a stale entry in RoundManager and the round never ends.
        env.task.wait=function()
            if q.leave and #clients==2 then world.Players.PlayerRemoving:Fire(table.remove(clients)) end
            for _,player in clients do player.Character.Humanoid.Died:Fire() end
        end
    end
    result=luau.load(q.code,{injectGlobals=false,environment=env,debugName='Studio'})()
else
    for _,o in remotes:GetDescendants() do
        o.OnClientEvent=signal(); function o:FireAllClients(v) self.OnClientEvent:Fire(v) end
    end
    for _,o in scripts do if not o:IsA('ModuleScript') then play(o) end end
    for _,o in hud:GetDescendants() do if o:IsA('GuiButton') then o.Activated:Fire(); run[o.Name]=o.attrs.Open or false end end
    for _,o in bosses:GetDescendants() do if o:IsA('Humanoid') then run[o.Parent.Name]={o.Health,o.MaxHealth,o.HealthDisplayType,o.Parent.attrs.Damage} end end
    for _,o in sound:GetDescendants() do run[o.Name]={o.Asset,o.Volume} end
    run.layout=hud.ShopButton.Position
    run.roster=play(combat.BossRoster)
    run.settings=ws.attrs
    join()
    if q.token then join() end
    run.players=#clients
    run.saved=store.Source
end
for path,v in written do q.edits[path]=v end
print(encode({result=result,log=log,history=history,edits=q.edits,reads=reads,run=run,token=q.token}))
