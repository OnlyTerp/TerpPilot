-- The only remote is server-to-client. The input surface is Roblox movement and ProximityPrompts.
local p = game:GetService('Players').LocalPlayer
local hud = p:WaitForChild('PlayerGui'):WaitForChild('PilotHUD')
local status, hint, warning = hud:WaitForChild('Status'), hud:WaitForChild('Hint'), hud:WaitForChild('Warning')
local function value(name) return p:GetAttribute(name) or 0 end
local function update()
    warning.Visible = p:GetAttribute('Unsaved') == true
    warning.Text = 'Progress will not save this visit'
    local words = {'Coins '..value('Coins')}
    if spec.kind=='obby' then
        table.insert(words,'Jump '..value('Step')..'/'..spec.count)
        if spec.timed then table.insert(words,'Best '..(value('Best')/10)..'s') end
    elseif spec.kind=='tycoon' and not spec.auto then table.insert(words,'Collect '..value('Bank')) end
    if spec.sell or spec.unlock~='' then table.insert(words,spec.item..' '..value('Stock')) end
    if spec.kind=='craft' then table.insert(words,spec.product..' '..value('Goods')) end
    if spec.unlock~='' and value('Access')>0 then table.insert(words,'Unlocked '..value('Access')) end
    if spec.goal>0 then table.insert(words,value('Collected')..'/'..spec.goal) end
    if spec.kind=='obby' or spec.goal>0 then table.insert(words,'Wins '..value('Wins')) end
    if spec.levels>0 then
        local level = value('Level')
        table.insert(words,'Level '..level..(if level>=spec.levels then ' max' else ' / Next: '..(level+1)))
    end
    status.Text = if p:GetAttribute('Ready') then table.concat(words,'   ') else 'Loading progress'
end
for _,name in {'Ready','Unsaved','Coins','Step','Bank','Best','Stock','Goods','Access','Collected','Level','Wins'} do
    p:GetAttributeChangedSignal(name):Connect(update)
end
update()
local serial = 0
local function say(message,item)
    serial += 1
    local token = serial
    hint.Visible = true
    hint.Text = message
    task.delay(3,function() if token==serial then hint.Visible = false end end)
    if item then
        item.LocalTransparencyModifier = 1
        task.delay(4,function() if item.Parent then item.LocalTransparencyModifier = 0 end end)
    end
end
game:GetService('ReplicatedStorage'):WaitForChild('PilotProgress'):WaitForChild('Notice').OnClientEvent:Connect(say)
if spec.kind=='obby' then say('Jump along the markers to the gold finish')
elseif spec.kind=='tycoon' then say(if spec.auto then 'Your machine earns play coins' else 'Collect play coins at the gold machine')
elseif spec.kind=='craft' then say('Get '..spec.item..', use the '..spec.machine..', sell at the counter')
elseif spec.unlock~='' then say('Get a '..spec.item..' for the '..(if spec.unlock=='portal' then 'chest' else 'door'))
else say('Walk into the pickups'..(if spec.sell then ' and sell at the green stand' else '')) end
