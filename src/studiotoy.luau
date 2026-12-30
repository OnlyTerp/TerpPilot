-- All positions in the same 80-stud square. The route folds right and back towards spawn.
local ink, mint, gold, blue = rgb(27,45,63), rgb(90,225,165), rgb(255,197,75), rgb(90,157,225)
local function block(name, at, size, color, material, solid)
    return make('Part', root, {Name=name, Position=at, Size=size, Color=color, Material=material or 'SmoothPlastic', CanCollide=solid ~= false})
end
local function route(i)
    if i <= 3 then return v3(0,.6,-10*i) end
    if i <= 6 then return v3(10*(i-3),.6,-30) end
    return v3(30,.6,-30+10*(i-6))
end
local function label(p, words, h)
    local sign = make('BillboardGui',p,{Name='Sign',Size=UDim2.fromOffset(166,32),StudsOffset=v3(0,h,0),MaxDistance=55})
    local caption = make('TextLabel',sign,{Name='Caption', Size=UDim2.fromScale(1,1),BackgroundTransparency=.12, BackgroundColor3=ink,TextColor3=rgb(255,248,220),TextScaled=true,Font='GothamBold',Text=words})
    make('UITextSizeConstraint',caption,{MaxTextSize=16})
end
local function stand(name, pos, color, action, caption)
    local pad = block(name,pos,v3(5,2,4),color,'Metal')
    block(name..'Base',pos-v3(0,.8,0),v3(6,.4,5),ink,'Slate')
    block(name..'Edge',pos+v3(0,1,0),v3(5,.25,4),color,'Neon',false)
    label(pad,caption,4)
    make('ProximityPrompt',pad,{Name='Interact',ActionText=action,ObjectText=caption,RequiresLineOfSight=false,MaxActivationDistance=9,GamepadKeyCode='ButtonX',KeyboardKeyCode='E',ClickablePrompt=true})
end
-- piece Progress
make('RemoteEvent',shared,{Name='Notice'})
local hud = make('ScreenGui',game.StarterGui,{Name='PilotHUD',ResetOnSpawn=false})
for i, name in {'Status','Hint','Warning'} do
    local line = make('TextLabel',hud,{Name=name,Text='',Position=UDim2.fromScale(.5,.02+(i-1)*.07),AnchorPoint=v2(.5,0),Size=UDim2.fromScale(.78,.06),TextScaled=true,Font='GothamBold',TextColor3=if i==1 then gold elseif i==2 then mint else rgb(255,146,125),BackgroundColor3=ink,BackgroundTransparency=.12,Visible=i==1})
    make('UITextSizeConstraint',line,{MaxTextSize=20})
    make('UICorner',line,{CornerRadius=UDim.new(0,7)})
end
-- piece Course
for i=1,spec.count do
    local at = route(i)
    local pad = block('Pad'..i,at,v3(7.5,1.2,7.5),if i==spec.count then gold else blue,'Metal')
    block('Skirt'..i,at-v3(0,.4,0),v3(7.7,.35,7.7),ink,'Slate',false)
    if i == spec.count then label(pad,'Finish',4) else
        local dir = (route(i+1) - at).Unit
        local bar = block('Aim'..i,at+dir*3+v3(0,.63,0),v3(2.5,.05,.4),mint,'Neon',false)
        if dir.X ~= 0 then bar.Size = v3(.4,.05,2.5) end
    end
end
-- piece Checkpoints
for _, i in spec.stages do
    local flag = block('Flag'..i,route(i)+v3(0,.65,0),v3(7.3,.1,7.3),mint,'Neon',false)
    block('Pole'..i,route(i)+v3(-3,3,3),v3(.2,5,.2),ink,'Metal',false)
    block('Pennant'..i,route(i)+v3(-2,5,3),v3(2,1,.2),mint,'SmoothPlastic',false)
end
-- piece Lava
block('Lava',v3(15,.13,-21),v3(39,.25,32),rgb(245,69,29),'CrackedLava',false)
-- piece Pickups
for i=1,spec.count do
    local at = if spec.kind=='obby' then route(i)+v3(0,2,0) else v3(((i-1)%4-1.5)*7,2,-12-math.floor((i-1)/4)*8)
    local item = block('Pickup'..i,at,v3(2.5,2.5,2.5),if i%2==1 then gold else rgb(255,230,90),'Neon',false)
    item.Shape = Enum.PartType.Ball
    if i==1 and spec.kind=='gather' then label(item,spec.item,2.5) end
end
-- piece Factory
stand('Collector',v3(0,1,-14),gold,'Collect',if spec.auto then 'Automatic income' else 'Collect coins')
if spec.auto then root.Collector.Interact:Destroy() end
block('Machine',v3(0,3,-21),v3(7,6,5),ink,'Metal')
block('Hopper',v3(0,6,-19),v3(5,1.5,4),blue,'DiamondPlate')
block('Slide',v3(0,1,-17),v3(4,1,5),mint,'Metal')
block('Crate',v3(0,4,-16),v3(1.6,1.6,1.6),gold,'Neon',false)
-- piece Harvest
local farm = spec.source=='plot'
stand('Source',v3(0,1,-11),if farm then mint else blue,if farm then 'Harvest' else 'Drill',spec.item..' '..spec.source)
for i=-1,1 do
    local at = v3(i*4,.5,-16)
    block('Bed'..(i+2),at,v3(3.8,1,4),if farm then rgb(105,77,52) else ink,'Slate')
    for n=-1,1 do
        block('Crop'..(i+2)..(n+2),at+v3(n,1.5,n),if farm then v3(.4,2.6,.4) else v3(1.4,2,1.4),if farm then gold else rgb(52,64,72),if farm then 'Grass' else 'Rock')
    end
end
if not farm then
    block('Shaft',v3(0,6,-16),v3(1,4,1),blue,'Metal')
    block('Bit',v3(0,3.8,-16),v3(1.8,1.2,1.8),gold,'DiamondPlate')
end
-- piece Workshop
stand('Processor',v3(-14,1,-18),gold,'Make '..spec.product,spec.machine)
block('Kiln',v3(-14,3,-23),v3(6,6,5),ink,'Brick')
block('Chimney',v3(-15,7,-23),v3(2,3,2),ink,'Brick')
block('Heat',v3(-14,3,-20.45),v3(4,2,.2),rgb(253,118,56),'Neon')
-- piece Market
local goods = if spec.kind=='craft' then spec.product else spec.item
stand('Market',v3(-18,1,-5),mint,'Sell all','Sell '..goods)
if spec.visitors then
    npc('Customer',root,v3(-31,0,-5),{shirt=blue,legs=ink,title='Customer',speed=8})
end
-- piece Locks
local chest = spec.unlock=='portal'
for i=1,if chest then 1 else 2 do
    local x = if i==1 then -12 else 12
    local pos = v3(x,1,-32)
    stand('Lock'..i,pos,gold,if chest then 'Deposit' else 'Unlock',spec.item..(if chest then ' chest' else ' door'))
    if chest then
        block('Cover1',pos+v3(0,1.6,0),v3(5.2,1,4.2),ink,'Wood',false)
    else
        block('Cover'..i,pos+v3(0,4,-3),v3(8,10,1),blue,'Wood')
        for _,d in {-4,4} do
            block('Side'..i..(d+5),pos+v3(d,4,-6),v3(1,10,7),ink,'Brick')
        end
        block('Back'..i,pos+v3(0,4,-9),v3(8,10,1),ink,'Brick')
        block('Roof'..i,pos+v3(0,9,-6),v3(9,.5,7),ink,'Brick')
    end
end
-- piece Prizes
if spec.unlock=='portal' then
    local portal = block('Portal',v3(5,3,-33),v3(5,6,1),blue,'Neon',false)
    label(portal,'Bonus portal',4)
    local bonus = block('Bonus',v3(28,10,15),v3(16,2,16),mint,'Grass')
    label(bonus,'Bonus island',5)
    for i=1,5 do
        block('Star'..i,v3(22+i*2,13,21),v3(.65,i%2+1,.65),gold,'Neon',false)
    end
else
    for i=1,2 do
        local coin = block('Prize'..i,v3(if i==1 then -12 else 12,2,-38),v3(.6,2.5,2.5),gold,'Neon',false)
        coin.Shape = Enum.PartType.Cylinder
    end
end
-- piece Shop
stand('Shop',v3(18,1,-4),blue,'Upgrade '..spec.boost,'Pretend shop - play coins')
-- piece Board
block('BoardStand',v3(-15,2,5),v3(1,4,1),ink,'Wood')
local panel = block('Scores',v3(-15,6,5),v3(10,6,.5),blue,'Wood')
local face = make('BillboardGui',panel,{Name='Ranking',Size=UDim2.fromOffset(202,110),MaxDistance=35})
make('TextLabel',face,{Name='Rows',Text='Scores',Size=UDim2.fromScale(1,1),TextSize=15,Font='GothamBold',TextColor3=gold,BackgroundColor3=ink})
