-- Studio Edit double: Lune datatypes, axis-aligned geometry and reversible property writes.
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
    return self.ClassName==k or k=='BasePart' and (self.ClassName=='Part' or self.ClassName=='SpawnLocation')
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
    return cf((high+low)/2)*self.WorldPivot.Rotation,high-low
end
local ws=add(nil,'Workspace')
local storage=add(nil,'ServerStorage')
local gui=add(nil,'StarterGui')
local lighting=add(nil,'Lighting');lighting.ClockTime=14;lighting.Brightness=3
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
local road=part(ws,'Road',0,-.5,0,14,1,152)
if q.obstacle=='gap' then
    part(ws,'Baseplate',-59,-2,0,132,2,250)
else
    part(ws,'Baseplate',0,-2,0,250,2,250)
end
if q.obstacle and q.obstacle~='gap' then
    local path=q.obstacle=='GardenPath'
    part(ws,q.obstacle,12,if path then -.95 else 1,11,7,if path then .1 else 4,10)
end
if q.crossing then part(ws,'Wall',0,2,5,14,4,.3) end
part(ws,'Spawn',0,.25,67,5,.5,5,'SpawnLocation')
part(ws,q.goal or 'Arena',0,3,-66,14,6,4)
local sign=part(ws,(q.sign or 'Lobby')..'Sign',-12,6,22,5,1,.4)
local face=add(sign,'SurfaceGui');face.Face=r.Enum.NormalId.Back
local label=add(face,'TextLabel');label.Text=q.sign or 'Lobby';label.TextScaled=false;label.TextSize=9;label.Size=u(1,0,1,0);label.Position=u(0,0,0,0);label.TextColor3=col(80,80,80);label.BackgroundColor3=col(35,42,51);label.BackgroundTransparency=0
local district=add(ws,'Folder',q.district or 'City')
local buildings=add(district,'Folder','Buildings')
for i=1,60 do
    local a=add(buildings,'Model','Block'..i)
    for j=1,60 do
        local p=part(a,'Brick'..j,35+i,j,20,1,1,1);p.Anchored=j%3==0
    end
end
part(ws,'Boat',-33,0,20,6,2,6).Anchored=false
local basement=add(ws,'Folder','Basement');part(basement,'Floor',10,-36,27,20,1,20)
for i=1,9 do part(ws,'Debris'..i,-i,-50,12,1,1,1).Anchored=false end
local grove=add(ws,'Folder','Grove')
for i=1,12 do
    local tree=model(grove,'Old'..(q.tree or 'Tree'),if i%2==1 then -21 else 21,65-i*10,5)
    tree:PivotTo(tree.WorldPivot+v(0,-1,0))
    if i%2==0 then tree:PivotTo(tree.WorldPivot*r.CFrame.Angles(0,math.pi,0)) end
end
local donor=model(storage,'New'..(q.tree or 'Tree'),0,0,9)
local lamp=model(storage,'StreetLamp',0,0,6)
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
    neighbor.Parent=screen
end
if q.sel=='road' then selected={road} elseif q.sel=='lamp' then selected={lamp} end
-- Broad phase for independent ray/box tests. Store the initial part extents;
-- post-edit probes use the live scene rather than this index.
local buckets={}
for _,p in ws:GetDescendants() do
    if p.CanQuery then
        for i=math.floor((p.CFrame.Position.X-p.Size.X/2)/10),math.floor((p.CFrame.Position.X+p.Size.X/2)/10) do
            buckets[i]=buckets[i] or {}
            table.insert(buckets[i],p)
        end
    end
end
local function candidates(a,b)
    if #marks>0 or recording then return objects end
    local result,seen={},{}
    for i=math.floor(math.min(a,b)/10),math.floor(math.max(a,b)/10) do
        for _,p in buckets[i] or {} do
            if not seen[p] then table.insert(result,p);seen[p]=true end
        end
    end
    return result
end
local function excluded(p,params)
    if not params then return false end
    for _,a in params.FilterDescendantsInstances or {} do if p==a or p:IsDescendantOf(a) then return true end end
    return false
end
function methods:Raycast(origin,direction,params)
    stats.rays+=1
    local best,hit=1.000001,nil
    for _,p in candidates(origin.X,origin.X+direction.X) do
        if p.CanQuery and p:IsDescendantOf(ws) and not excluded(p,params) then
            local near,far=0,1
            for _,axis in {'X','Y','Z'} do
                local dx=direction[axis];local extent=p.Size[axis]/2;local mid=p.CFrame.Position[axis]-origin[axis]
                if dx==0 then if math.abs(mid)>extent then far=-1;break end
                else
                    local lo,hi=(mid-extent)/dx,(mid+extent)/dx
                    near=math.max(near,math.min(lo,hi));far=math.min(far,math.max(lo,hi))
                end
            end
            if near<=far and near<best then best=near;hit={Instance=p,Position=origin+direction*near,Normal=v(0,1,0)} end
        end
    end
    return hit
end
function methods:GetPartBoundsInBox(box,size,params)
    local hits={}
    for _,p in candidates(box.Position.X-size.X/2,box.Position.X+size.X/2) do
        if p.CanQuery and p:IsDescendantOf(ws) and not excluded(p,params) then
            local d=box.Position-p.CFrame.Position;local e=(size+p.Size)/2
            if math.abs(d.X)<e.X and math.abs(d.Y)<e.Y and math.abs(d.Z)<e.Z then table.insert(hits,p) end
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
            if o:IsA('BasePart') then row.at=arr(o.CFrame.Position);row.dir=arr(o.CFrame.LookVector);row.size=arr(o.Size);row.anchor=o.Anchored;row.solid=o.CanCollide end
            if o.WorldPivot then row.at=arr(o.WorldPivot.Position);row.dir=arr(o.WorldPivot.LookVector) end
            if o==lighting then row.clock=o.ClockTime;row.bright=o.Brightness;row.ambient=o.Ambient and o.Ambient:ToHex();row.outdoor=o.OutdoorAmbient and o.OutdoorAmbient:ToHex() end
            if o.CornerRadius then row.radius=o.CornerRadius.Offset end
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
    elseif input.stale then lamp.id='replaced';write({})
    else
        stats={rays=0,yields=0,peak=0}
        local start=os.clock();local sample=start
        local function checkpoint()
            stats.peak=math.max(stats.peak,os.clock()-sample);sample=os.clock()
        end
        local env={game=game,workspace=ws,Vector3=r.Vector3,CFrame=r.CFrame,UDim2=r.UDim2,Vector2=r.Vector2,Color3=r.Color3,Enum=r.Enum,
            RaycastParams={new=function() return {} end},OverlapParams={new=function() return {} end},Instance={new=function(k) return add(nil,k) end},
            task={wait=function() stats.yields+=1;checkpoint() end}}
        local ok,answer=pcall(luau.load(input.code,{environment=env,injectGlobals=true}))
        checkpoint();stats.seconds=os.clock()-start
        write({result=if ok then answer else 'ERROR '..tostring(answer),stats=stats})
    end
end
