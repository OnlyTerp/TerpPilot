-- Studio Edit double: Lune datatypes, upright boxes, sampled Terrain and reversible writes.
local io = require('@lune/stdio')
local serde = require('@lune/serde')
local r = require('@lune/roblox')
local luau = require('@lune/luau')
local function read()
    local s = io.readLine()
    if s and #s>0 then return serde.decode('json',s) end
end
local q = read()
local v,cf,u,col = r.Vector3.new,r.CFrame.new,r.UDim2.new,r.Color3.fromRGB
local game = {GameId=0,PlaceId=if q.live then 42 else 0}
local objects, selected, marks, changes, recording, redo = {}, {}, {}, {}, nil, nil
local stats = {}
local methods = {}
local function set(t,k,value)
    if k=='Parent' then
        if t.props.Parent then t.props.Parent.children[t]=nil end
        if value then value.children[t]=true end
    end
    t.props[k]=value
end
local mt = {__index=function(t,k) return methods[k] or t.props[k] end, __newindex=function(t,k,value)
    if recording and q.failAt and #recording==q.failAt then error('write rejected') end
    if recording then table.insert(recording,{t,k,t.props[k]}) end
    set(t,k,value)
end}
local function add(parent,kind,name)
    local obj=setmetatable({props={ClassName=kind,Name=name or kind,Archivable=true},children={},id='id'..(#objects+1)},mt)
    set(obj,'Parent',parent)
    table.insert(objects,obj)
    return obj
end
function methods:IsA(k)
    return self.ClassName==k or k=='BasePart' and (self.ClassName=='Part' or self.ClassName=='SpawnLocation' or self.ClassName=='Terrain')
        or k=='Light' and self.ClassName=='PointLight' or k=='Constraint' and self.ClassName=='PrismaticConstraint'
        or k=='GuiButton' and self.ClassName=='TextButton' or k=='LuaSourceContainer' and self.ClassName:find('Script')~=nil
end
function methods:GetDebugId() return self.id end
function methods:GetFullName() return if self.Parent then self.Parent:GetFullName()..'.'..self.Name else self.Name end
function methods:IsDescendantOf(p)
    local o=self.Parent
    while o do if o==p then return true end; o=o.Parent end
    return false
end
function methods:GetDescendants()
    local a={}
    local function walk(parent)
        for o in parent.children do table.insert(a,o);walk(o) end
    end
    walk(self)
    return a
end
function methods:GetChildren()
    local a={}
    for o in self.children do table.insert(a,o) end
    return a
end
function methods:FindFirstChild(name)
    for o in self.children do if o.Name==name then return o end end
end
function methods:FindFirstChildOfClass(kind)
    for o in self.children do if o.ClassName==kind then return o end end
end
function methods:FindFirstChildWhichIsA(kind,deep)
    for _,o in (if deep then self:GetDescendants() else self:GetChildren()) do if o:IsA(kind) then return o end end
end
function methods:Clone()
    assert(self.Archivable)
    local o=add(nil,self.ClassName)
    o.props=table.clone(self.props);o.props.Parent=nil
    for _,child in self:GetChildren() do if child.Archivable then child:Clone().Parent=o end end
    return o
end
function methods:GetConnectedParts() return {} end
function methods:GetPivot() return self.CFrame or self.WorldPivot end
function methods:PivotTo(pose)
    local d=pose*self:GetPivot():Inverse()
    for _,p in self:GetDescendants() do if p:IsA('BasePart') then p.CFrame=d*p.CFrame end end
    self.WorldPivot=pose
end
function methods:GetBoundingBox()
    local low,high=v(1e6,1e6,1e6),v(-1e6,-1e6,-1e6)
    for _,p in self:GetDescendants() do
        if p:IsA('BasePart') then
            low=low:Min(p.CFrame.Position-p.Size/2);high=high:Max(p.CFrame.Position+p.Size/2)
        end
    end
    return cf((high+low)/2)*(self.WorldPivot or cf()).Rotation,high-low
end
local ws=add(nil,'Workspace')
local storage=add(nil,'ServerStorage')
local gui=add(nil,'StarterGui')
local lighting=add(nil,'Lighting');lighting.ClockTime=14;lighting.Brightness=3;lighting.Ambient=col(70,70,70);lighting.OutdoorAmbient=col(70,70,70)
local history={}
function history:TryBeginRecording(mark) assert(not recording);recording={};return mark end
local function revert(list)
    for i=#list,1,-1 do local t=list[i]; set(t[1],t[2],t[3]) end
end
function history:FinishRecording(mark,what)
    if what==r.Enum.FinishRecordingOperation.Commit then table.insert(marks,mark);table.insert(changes,recording)
    else revert(recording) end
    recording=nil
end
function history:GetCanUndo() return #marks>0,marks[#marks] end
function history:Undo() redo=table.remove(marks);revert(table.remove(changes)) end
function history:GetCanRedo() return redo~=nil,redo end
local services={Workspace=ws,Lighting=lighting,ServerStorage=storage,StarterGui=gui,Selection={Get=function() return selected end},
    EncodingService={ComputeStringHash=function(_,s) return serde.hash('sha256',s) end},
    RunService={IsRunning=function() return false end}, ChangeHistoryService=history,
    HttpService={JSONEncode=function(_,data) return serde.encode('json',data) end, JSONDecode=function(_,s) return serde.decode('json',s) end}}
function game:GetService(k) return assert(services[k],k) end
local function part(p,name,x,y,z,w,h,d,kind)
    local a=add(p,kind or 'Part',name)
    a.CFrame=cf(x,y,z);a.Size=v(w,h,d);a.Anchored=true;a.CanCollide=true;a.CanQuery=true;a.Locked=false;a.Transparency=0;a.Color=col(93,130,95)
    return a
end
local function model(root,name,x,z,h)
    local a=add(root,'Model',name);a.WorldPivot=cf(x,0,z)
    part(a,'Stem',x,h/4,z,.7,h/2,.7);part(a,'Top',x,h*.75,z,h/2,h/2,h/2)
    return a
end
local city,hills,sky,shop=q.map=='city',q.map=='hills',q.map=='sky',q.map=='shop'
local level=if sky then 68 else 0
local cells,terrain,road={}
if hills then
    terrain=add(ws,'Terrain')
    terrain.Anchored=true;terrain.CanCollide=true
    -- Eight-stud columns; a river cuts the pass. Probes return Terrain, not Parts.
    for i=-12,11 do
        for j=-12,11 do
            local x,z=i*8+4,j*8+4
            local water=math.abs(z)<=12
            local top=if water then -12 else math.floor((70-z)/18)-2+math.floor((math.abs(x)-24)/16)
            if math.abs(x)>58 then top+=math.floor(6*math.sin(x*.04+z*.08)) end
            table.insert(cells,{x,top,z,water})
        end
    end
    road=add(ws,'Model','Road')
    local bridge=add(road,'Model','Bridge')
    local function bend(z) return 24*math.cos(z*math.pi/140) end
    for z=-65,65,10 do
        local a,b=bend(z-5),bend(z+5)
        local y=math.floor((70-z)/18)
        local deck=part(if math.abs(z)<20 then bridge else road,'Part',(a+b)/2,y-.5,z,14,1,math.sqrt(100+(a-b)^2)+.5)
        deck.CFrame*=r.CFrame.Angles(0,math.atan((b-a)/10),0)
        if math.abs(z)<20 then
            for _,side in {-1,1} do
                local rail=part(bridge,'Part',0,0,0,.6,3,deck.Size.Z)
                rail.CFrame=deck.CFrame*cf(side*6.7,2,0)
                part(bridge,'Pier',(a+b)/2+side*5,(y-15)/2,z,2,y+13,2)
            end
        end
    end
    part(ws,'Road',-45,2,-38,10,1,16)
elseif sky then
    road=part(ws,'Part',0,level-1,60,24,2,32)
    local course=add(ws,'Model','Model')
    for i=1,7 do
        if q.void and i>2 and i<6 then continue end
        local p=part(course,'Part',if i==7 then 0 else (-1)^i*6,level+i*2-1,60-18*i,16,2,12)
        if i==2 or i==5 then
            p.Anchored=false
            local rail=part(course,'Rail',0,level+i*2-3,60-18*i,32,1,1)
            local motor=add(p,'PrismaticConstraint')
            motor.Attachment0=add(rail,'Attachment');motor.Attachment1=add(p,'Attachment')
            motor.ActuatorType=r.Enum.ActuatorType.Motor;motor.Velocity=6
        end
    end
    part(ws,'Part',0,0,0,32,2,32)
elseif shop then
    -- A two-floor shop: door, aisle, counters, shelves, twelve stairs to an upper floor with a rail.
    road=part(ws,'Aisle',0,-.5,0,14,1,100)
    part(ws,'Path',0,-.5,63,14,1,26)
    local house=add(ws,'Model','Store')
    for _,side in {-1,1} do
        part(house,'Floor',side*28.5,-.5,0,43,1,100)
        part(house,'Wall',side*50.5,11.5,0,1,25,102)
        part(house,'Wall',side*27.5,11.5,50.5,45,25,1)
        for _,z in {30,6,-20} do part(house,'Counter',side*15,1.75,z,6,3.5,4) end
        for _,z in {38,14,-30} do part(house,'Shelf',side*31,4,z,2,8,14) end
    end
    part(house,'Lintel',0,17,50.5,10,14,1)
    part(house,'Wall',0,11.5,-50.5,102,25,1)
    part(house,'Roof',0,24.5,0,102,1,102)
    part(house,'UpperFloor',0,11.5,-33,100,1,34)
    for i=1,12 do part(house,'Stair',24,i-.5,10-i*2,8,1,2) end
    for i=1,11 do part(house,'Stair',24,(i-1)/2,9-i*2,7.9,i-.02,.02) end
    part(house,'Rail',-15.5,13.5,-16.3,69,3,.5)
    part(house,'Rail',39.5,13.5,-16.3,21,3,.5)
else
    road=part(ws,'Road',0,-.5,0,14,1,152)
end
if city then
    for _,z in {-38,0,38} do
        for _,side in {-1,1} do part(ws,'Road',side*53,-.5,z,92,1,12) end
    end
    for _,x in {-11,11} do
        for _,z in {-57,-19,19,57} do part(ws,'Crosswalk',x,-.65,z,8,1.3,26) end
    end
end
if hills or sky then
    if sky then
        local reserve=add(ws,'Model','Model')
        part(reserve,'Part',-34,42,0,14,2,14).Anchored=false
    end
elseif q.obstacle=='gap' then
    part(ws,'Baseplate',-59,-2,0,132,2,250)
else
    part(ws,'Baseplate',0,-2,0,250,2,250)
end
if q.obstacle and q.obstacle~='gap' then
    local path=q.obstacle=='GardenPath'
    part(ws,q.obstacle,12,if path then -.95 else 1,11,7,if path then .1 else 4,10)
end
if q.crossing then part(ws,'Wall',0,2,5,14,4,.3) end
part(ws,'Spawn',if hills then 1.5 else 0,level+.25,67,5,.5,5,'SpawnLocation')
part(ws,q.goal or 'Arena',if hills then 2.6 else 0,level+3+(if hills then 7 elseif sky then 14 elseif shop then 12 else 0),if shop then -44 else -66,14,6,4)
local sign=part(ws,(q.sign or 'Lobby')..'Sign',if shop then -3 else -12,if shop then 8 else level+6,if sky then 45 elseif shop then 30 else 22,5,1,.4)
local face=add(sign,'SurfaceGui');face.Face=r.Enum.NormalId.Back
local label=add(face,'TextLabel');label.Text=q.sign or 'Lobby';label.TextScaled=false;label.TextSize=9;label.Size=u(1,0,1,0);label.Position=u(0,0,0,0);label.TextColor3=col(80,80,80);label.BackgroundColor3=col(35,42,51);label.BackgroundTransparency=0
local district=add(ws,'Folder',q.district or 'City')
if q.twinFolder then add(ws,'Folder',district.Name) end
local buildings=add(district,'Folder','Buildings')
if q.map then
    for i=1,12 do
        local a=add(buildings,'Model','Model')
        local side=if i%2==0 then 1 else -1
        local x=side*(if city then 42 else 74)
        local z=if city then ({-76,-57,-19,19,57,76})[math.ceil(i/2)] else 60-math.floor((i-1)/2)*24
        local y=if sky then 46+i*2 elseif hills then 10 else -1
        local function block(dx,dy,dz,w,h,d)
            return part(a,'Part',x+side*dx,y+dy,z+dz,w,h,d)
        end
        if hills then block(0,-13,0,24,26,18) else block(0,-1,0,24,2,18) end
        -- Two rooms above one another. Leave the stairwell open on the far side.
        block(-3,10,0,18,1,18)
        block(0,20,0,24,1,18)
        for step=1,10 do block(9,step-.1,7-step*1.35,6,1.2,1.35) end
        for _,edge in {-1,1} do block(0,10,edge*8.75,24,20,.5) end
        for floor=0,1 do
            for _,e in {-1,1} do block(-11.75,5+floor*10,e*6, .5,10,6) end
            block(-11.75,8.75+floor*10,0,.5,2.5,6)
            if floor==1 then block(-14,10,0,4,1,8) end
            add(block(0,9+floor*10,0,1,.5,1),'PointLight')
        end
        for j=0,299 do
            local p=block(12,.5+math.floor(j/15),j%15-7,1,1,1)
            p.Anchored=j%3==0
        end
    end
    if q.twins then add(ws,'Model',district.Name) end
    if sky then
        local moving=add(ws,'Folder','Lifts')
        local lift=part(moving,'Part',22,78,10,9,1,9)
        lift.Anchored=false
        add(lift,'PrismaticConstraint')
    end
else
    for i=1,60 do
        local a=add(buildings,'Model','Block'..i)
        for j=1,60 do
            local p=part(a,'Brick'..j,35+i,j,20,1,1,1);p.Anchored=j%3==0
            if q.sel=='brick' and i==8 and j==5 then selected={p} end
        end
    end
    part(ws,'Boat',-33,0,20,6,2,6).Anchored=false
end
local basement=add(ws,'Folder','Basement');part(basement,'Floor',10,-36,27,20,1,20)
for i=1,9 do part(ws,'Debris'..i,-i,-50,12,1,1,1).Anchored=false end
for i,name in q.fallen or {} do part(ws,name,3*i,-62,21,1,1,1).Anchored=false end
local grove=add(ws,'Folder','Grove')
for i=1,12 do
    local x=if hills then 52 elseif city then 22 else 21
    x*=if i%2==1 then -1 else 1
    local z=if q.map then 60-math.floor((i-1)/2)*24 else 65-i*10
    if city then z=({-83,-64,-26,26,64,83})[math.ceil(i/2)] end
    local y=-1
    if hills then
        for _,cell in cells do if cell[1]==x and cell[3]==z then y=cell[2] end end
        if z==12 or z==-12 then
            if q.flood then y=-12 else
                y=2
                part(ws,'Island',x,y-8,z,10,16,10)
            end
        end
    elseif sky then
        x*=2;y=level+math.floor(i/2)*3
        part(ws,'Island',x,y-1,z,if q.ledge then .3 else 12,2,12)
    elseif shop then
        x=if i%2==1 then -41 else 41
        y=0;z=54-math.ceil(i/2)*10
    end
    local tree=model(grove,'Old'..(q.tree or 'Tree'),x,z,5)
    tree:PivotTo(tree.WorldPivot+v(0,y,0))
    if i%2==0 then tree:PivotTo(tree.WorldPivot*r.CFrame.Angles(0,math.pi,0)) end
    if q.map then tree.WorldPivot*=cf(i%3+1,2,-.5) end
    if q.sel=='tree' and i==8 then selected={tree} end
    if q.pickedTrees and i<=q.pickedTrees then table.insert(selected,tree) end
end
for i=1,q.moreTrees or 0 do model(grove,'OldTree',-120+i%20*4,-120+math.floor(i/20)*4,5) end
if q.single then selected={part(grove,'OldTree',-65,2,-75,3,6,3)} end
local donor=model(storage,'New'..(q.tree or 'Tree'),0,0,9)
local lamp=model(storage,'StreetLamp',0,0,6)
if q.map then donor.WorldPivot*=cf(-2,3,1);lamp.WorldPivot*=cf(1,2,-.5) end
if q.scripted then add(add(lamp,'Folder','Handle'),'ModuleScript','Foreign') end
if q.duplicate then model(storage,'StreetLamp',0,0,4) end
if q.block then part(ws,'Barrier',0,2,0,14,4,151) end
local screen=add(gui,'ScreenGui','HUD');screen.ScreenInsets=r.Enum.ScreenInsets.CoreUISafeInsets
local frame=add(screen,'Frame',q.shop or 'Shop');frame.AnchorPoint=r.Vector2.new(.5,.5);frame.Position=u(.5,0,.5,0)
frame.Size=if q.broken then u(0,530,0,380) else u(.84,0,.75,0)
for i,name in {'Equip','Browse','Details','Close'} do
    local b=add(frame,'TextButton',name);b.Text=name;b.Position=u(.08,0,.05+(i-1)*.24,0);b.Size=u(.84,0,0,if q.broken then 28 else 48)
    b.AnchorPoint=r.Vector2.new(0,0);b.TextSize=16;b.TextColor3=col(255,255,255);b.BackgroundColor3=if i==1 then col(0,102,91) else col(67,77,99)
    b.BackgroundTransparency=0;b.TextTransparency=0;b.Font=r.Enum.Font.GothamBold;b.BorderSizePixel=0
    b.FontFace=r.Font.fromEnum(b.Font)
    add(b,'UICorner').CornerRadius=r.UDim.new(0,if i==1 then 10 else 2)
    if i==1 and q.sel=='button' then selected={b} end
end
if q.neighbor then
    local neighbor=frame:Clone()
    neighbor.Name='Neighbor'
    neighbor.Visible=false
    neighbor.Parent=screen
end
if q.list then
    local list=add(frame,'Frame','List')
    for _,name in {'Sell','Buy'} do
        local b=frame:FindFirstChild('Browse'):Clone()
        b.Name=name;b.Text=name;b.Parent=list
    end
end
local choice=({road=road,lamp=lamp,sign=sign,grove=grove,district=district,frame=frame,debris=ws:FindFirstChild('Debris1')})[q.sel]
if choice then selected={choice} end
-- Broad phase for independent ray/box tests. Store the initial part extents;
-- post-edit probes use the live scene rather than this index.
local buckets={}
for _,p in ws:GetDescendants() do
    if p.CanQuery then
        local reach=(math.abs(p.CFrame.RightVector.X)*p.Size.X+math.abs(p.CFrame.LookVector.X)*p.Size.Z)/2
        local deep=(math.abs(p.CFrame.RightVector.Z)*p.Size.X+math.abs(p.CFrame.LookVector.Z)*p.Size.Z)/2
        for i=math.floor((p.CFrame.Position.X-reach)/10),math.floor((p.CFrame.Position.X+reach)/10) do
            for j=math.floor((p.CFrame.Position.Z-deep)/10),math.floor((p.CFrame.Position.Z+deep)/10) do
                local cell=i*1000+j
                buckets[cell]=buckets[cell] or {}
                table.insert(buckets[cell],p)
            end
        end
    end
end
local function candidates(a,b,c,d)
    if #marks>0 or recording then return objects end
    local i,j,k,l=math.floor(math.min(a,b)/10),math.floor(math.max(a,b)/10),math.floor(math.min(c,d)/10),math.floor(math.max(c,d)/10)
    if i==j and k==l then return buckets[i*1000+k] or {} end
    local result,seen={},{}
    for x=i,j do for z=k,l do
        for _,p in buckets[x*1000+z] or {} do
            if not seen[p] then table.insert(result,p);seen[p]=true end
        end
    end end
    return result
end
local function excluded(p,params)
    if not params then return false end
    if params.RespectCanCollide and not p.CanCollide then return true end
    for _,a in params.FilterDescendantsInstances or {} do if p==a or p:IsDescendantOf(a) then return true end end
    return false
end
function methods:Raycast(origin,direction,params)
    stats.rays+=1
    local best,hit=1.000001,nil
    for _,p in candidates(origin.X,origin.X+direction.X,origin.Z,origin.Z+direction.Z) do
        if p.CanQuery and p:IsDescendantOf(ws) and not excluded(p,params) then
            local near,far=0,1
            local a,b=p.CFrame:PointToObjectSpace(origin),p.CFrame:VectorToObjectSpace(direction)
            for _,axis in {'X','Y','Z'} do
                local dx=b[axis];local extent=p.Size[axis]/2;local mid=-a[axis]
                if dx==0 then if math.abs(mid)>extent then far=-1;break end
                else
                    local lo,hi=(mid-extent)/dx,(mid+extent)/dx
                    near=math.max(near,math.min(lo,hi));far=math.min(far,math.max(lo,hi))
                end
            end
            local h=p.Size/2
            local within=math.abs(a.X)<h.X and math.abs(a.Y)<h.Y and math.abs(a.Z)<h.Z
            if near<=far and near<best and not within then best=near;hit={Instance=p,Position=origin+direction*near,Normal=v(0,1,0)} end
        end
    end
    if terrain and not excluded(terrain,params) and direction.Y<0 then
        for _,cell in cells do
            local t=(cell[2]-origin.Y)/direction.Y
            if t>=0 and t<=1 and t<best then
                local pos=origin+direction*t
                if math.abs(pos.X-cell[1])<=4 and math.abs(pos.Z-cell[3])<=4 then
                    best=t;hit={Instance=terrain,Position=pos,Normal=v(0,1,0),Material=if cell[4] then r.Enum.Material.Water else r.Enum.Material.Grass}
                end
            end
        end
    end
    return hit
end
function methods:GetPartBoundsInBox(box,size,params)
    local hits={}
    local width=(math.abs(box.RightVector.X)*size.X+math.abs(box.LookVector.X)*size.Z)/2
    local depth=(math.abs(box.RightVector.Z)*size.X+math.abs(box.LookVector.Z)*size.Z)/2
    for _,p in candidates(box.Position.X-width,box.Position.X+width,box.Position.Z-depth,box.Position.Z+depth) do
        if p.CanQuery and p:IsDescendantOf(ws) and not excluded(p,params) then
            local d=box.Position-p.CFrame.Position
            if math.abs(d.Y)<(size.Y+p.Size.Y)/2 then
                local intersect=true
                for _,axis in {box.RightVector,box.LookVector,p.CFrame.RightVector,p.CFrame.LookVector} do
                    local function reach(c,s) return (math.abs(axis:Dot(c.RightVector))*s.X+math.abs(axis:Dot(c.LookVector))*s.Z)/2 end
                    if math.abs(d:Dot(axis))>=reach(box,size)+reach(p.CFrame,p.Size) then intersect=false;break end
                end
                if intersect then table.insert(hits,p) end
            end
        end
    end
    return hits
end
local function arr(x) return {x.X,x.Y,x.Z} end
local function ud(x) return {x.X.Scale,x.X.Offset,x.Y.Scale,x.Y.Offset} end
local function snapshot()
    local result={}
    for _,o in objects do
        if o==lighting or o:IsDescendantOf(ws) or o:IsDescendantOf(storage) or o:IsDescendantOf(gui) then
            local row={path=o:GetFullName(),kind=o.ClassName}
            if o==terrain then row.cells=cells
            elseif o:IsA('BasePart') then row.at=arr(o.CFrame.Position);row.dir=arr(o.CFrame.LookVector);row.size=arr(o.Size);row.anchor=o.Anchored;row.solid=o.CanCollide end
            if o.WorldPivot then row.at=arr(o.WorldPivot.Position);row.dir=arr(o.WorldPivot.LookVector) end
            if o==lighting then row.clock=o.ClockTime;row.bright=o.Brightness;row.ambient=o.Ambient and o.Ambient:ToHex();row.outdoor=o.OutdoorAmbient and o.OutdoorAmbient:ToHex() end
            if o.CornerRadius then row.radius=o.CornerRadius.Offset end
            if o.Visible~=nil then row.visible=o.Visible end
            if o.FontFace then row.font=tostring(o.FontFace);row.border=o.BorderSizePixel end
            if o.AnchorPoint then row.pivot={o.AnchorPoint.X,o.AnchorPoint.Y} end
            if o.Position then row.pos=ud(o.Position);row.size=ud(o.Size);row.text=o.Text;row.scaled=o.TextScaled;row.pt=o.TextSize;row.bg=o.BackgroundColor3 and o.BackgroundColor3:ToHex();row.fg=o.TextColor3 and o.TextColor3:ToHex() end
            result[o.id]=row
        end
    end
    return result
end
local function write(data) data.history=marks;io.write(serde.encode('json',data)..'\n') end
write({})
while true do
    local input=read();if not input then break end
    if input.state then write({result=snapshot()})
    elseif input.own then
        -- An edit of his own: a step in the history that is not ours.
        local mark=history:TryBeginRecording('his own');sign.Name='Renamed';history:FinishRecording(mark,r.Enum.FinishRecordingOperation.Commit)
        write({})
    elseif input.select then
        for _,o in screen:GetChildren() do if o.Name==input.select then for _,b in o:GetChildren() do if b.Name=='Equip' then selected={b} end end end end
        write({})
    elseif input.stale then lamp.id='replaced'..tostring(input.stale);write({})
    else
        stats={rays=0,yields=0,peak=0}
        local start=os.clock();local sample=start
        local function checkpoint()
            stats.peak=math.max(stats.peak,os.clock()-sample);sample=os.clock()
        end
        local env={game=game,workspace=ws,Vector3=r.Vector3,CFrame=r.CFrame,UDim2=r.UDim2,Vector2=r.Vector2,Color3=r.Color3,Enum=r.Enum,
            RaycastParams={new=function() return {} end},OverlapParams={new=function() return {} end},Instance={new=function(k)
                local o=add(nil,k)
                if k=='Part' then o.Transparency=0;o.Locked=false;o.Anchored=false;o.CanCollide=true;o.CanQuery=true end
                return o
            end},
            task={wait=function()
                stats.yields+=1
                if recording then
                    stats.pauses=(stats.pauses or 0)+1
                    if stats.pauses==(q.pauseAt or 1) then
                        if q.during=='play' then services.RunService.IsRunning=function() return true end
                        elseif q.during=='selection' then selected={sign}
                        elseif q.during=='edit' then district.Name='Renamed'
                        elseif q.during=='move' then
                            local brick=recording[1][1]
                            brick.CFrame=brick.CFrame+v(5,0,0)
                        elseif q.during=='added' then
                            local brick=recording[1][1]:Clone()
                            brick.Parent=district
                        end
                    end
                end
                checkpoint()
            end}}
        local ok,answer=pcall(luau.load(input.code,{environment=env,injectGlobals=true}))
        checkpoint();stats.seconds=os.clock()-start
        write({result=if ok then answer else 'ERROR '..tostring(answer),stats=stats})
    end
end
