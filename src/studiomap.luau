-- The same operation prepares the review and checks it at commit. Nothing from
-- the place is executable. No script source, even from a free model, is needed.
if game:GetService('RunService'):IsRunning() then return 'TP:moved' end
local http = game:GetService('HttpService')
local selection = game:GetService('Selection'):Get()
local op = q.op
local function ask(message) return 'TP:ask:'..message end
local function report(note) return 'TP:'..http:JSONEncode({note=note}) end
local function clean(name) return (name:lower():gsub('[ _%-]','')) end
local function unique(list, test)
    local result
    for _,o in list do
        if test(o) then
            if result then return nil end
            result=o
        end
    end
    return result
end
local function scripts(root)
    local count=0
    for _,child in root:GetDescendants() do
        if child:IsA('LuaSourceContainer') then count+=1 end
    end
    return count
end
if op=='scan' then
    if #selection~=1 or not selection[1]:IsA('Model') then return ask('Which model in an isolated copy should I scan first?') end
    local n=scripts(selection[1])
    return report(('Found %d scripts, including modules, under the selected model. No import or execution. Which model should you review manually before use?'):format(n))
end
if op=='lag' then
    local total,loose,meshes,colliders,largest,where=0,0,0,0,0,'none'
    local groups={}
    for i,o in workspace:GetDescendants() do
        if o:IsA('BasePart') then
            total+=1
            if o.CanCollide then colliders+=1 end
            if o:IsA('MeshPart') then meshes+=1 end
            if not o.Anchored then
                loose+=1
                local root=o
                while root.Parent and root.Parent~=workspace do root=root.Parent end
                groups[root]=(groups[root] or 0)+1
                if groups[root]>largest then largest=groups[root];where=root.Name end
            end
        end
        if i%500==0 then task.wait() end
    end
    return report(('Workspace: %d parts, %d unanchored (%d in %s), %d collidable, %d meshes. Physics is a candidate, not a measured cause. Compare Physics and render time in MicroProfiler. Nothing changed.'):format(total,loose,largest,where,colliders,meshes))
end
local function localEdit()
    return game.GameId==0 and game.PlaceId==0 and not game:GetService('RunService'):IsRunning()
end
if not localEdit() then return 'TP:local' end
local function named(list, class, suffix)
    local function find(words)
        local result
        for _,o in list do
            if class(o) then
                local n=clean(o.Name)
                local stem=suffix and n:match('^(.+)'..suffix..'$')
                if table.find(words,n) or stem and table.find(words,stem) then
                    if result then return false end
                    result=o
                end
            end
        end
        return result
    end
    local final=find(q.final)
    if final~=nil then return final end
    return find(q.words)
end
local function physical(o) return o:IsA('BasePart') end
local function safe(o)
    if physical(o) and o.Locked then return false end
    while o and o~=game do
        if clean(o.Name)=='packages' or o:FindFirstChildOfClass('PackageLink') then return false end
        o=o.Parent
    end
    return true
end
local function identity(o)
    return o:GetFullName()..'\0'..o.ClassName..'\0'..o:GetDebugId(32)
end
-- Only the local digest crosses the review, even for thousands of parts.
local keys,checked,writes={}, {}, {}
local lastYield=os.clock()
local function breathe()
    if os.clock()-lastYield>.005 then task.wait();lastYield=os.clock() end
end
local function bind(o,...)
    local id=checked[o] or identity(o)
    local values={id}
    for _,value in {...} do table.insert(values,tostring(value)) end
    table.insert(keys,table.concat(values,'\0'))
    checked[o]=id
end
local function change(o,key,value)
    local previous=o[key]
    bind(o,key,previous,value)
    if previous~=value then table.insert(writes,{o,key,previous,value}) end
end
local function field(o,key,value)
    o[key]=value
    assert(o[key]==value)
end
local note, apply
local v=Vector3.new
local function vacancy(box,size,ignore)
    local params=OverlapParams.new()
    params.FilterDescendantsInstances=ignore
    return #workspace:GetPartBoundsInBox(box,size-v(.02,.02,.02),params)==0
end
local function ground(at,ignore)
    local params=RaycastParams.new()
    params.FilterDescendantsInstances=ignore
    local hit=workspace:Raycast(at+v(0,6,0),v(0,-14,0),params)
    if hit and hit.Normal.Y>.99 and hit.Instance.Anchored and hit.Instance.CanCollide then
        bind(hit.Instance,hit.Position)
        return hit
    end
end
local function inspect(model)
    if not model.Archivable or not safe(model) or scripts(model)>0 then return false end
    bind(model,model:GetPivot())
    local n=0
    for _,p in model:GetDescendants() do
        if not p.Archivable or p:IsA('PackageLink') or p:IsA('Humanoid') then return false end
        if physical(p) then
            if p.Locked then return false end
            n+=1
            bind(p,p.Size,p.CFrame,p.Anchored,p.Color,p.Transparency)
        else bind(p) end
    end
    return n>0
end
if op=='lamps' or op=='trees' then
    local source=unique(game:GetService('ServerStorage'):GetDescendants(),function(o)
        local name=clean(o.Name)
        return o:IsA('Model') and (if op=='trees' then name==q.new else name=='streetlamp' or name=='lamppost' or name=='streetlight')
    end)
    if not source then return ask('Which single model in ServerStorage should I copy?') end
    if scripts(source)>0 then return ask('The source contains scripts. Nothing copied or run. Which script-free model should I use?') end
    if not inspect(source) then return ask('Which unpackaged, editable model should I copy?') end
    local box,size=source:GetBoundingBox()
    local offset=box:ToObjectSpace(source:GetPivot())
    local places={}
    local function place(parent,pose,old)
        local bounds=pose*offset:Inverse()
        if not vacancy(bounds,size,if old then {old} else {}) then return false end
        for _,other in places do
            local d=bounds.Position-other.box.Position
            if math.abs(d.Y)<size.Y and v(d.X,0,d.Z).Magnitude<math.sqrt(size.X^2+size.Z^2) then return false end
        end
        bind(parent,pose)
        table.insert(places,{parent=parent,pose=pose,old=old,box=bounds})
        return true
    end
    if op=='lamps' then
        local road=selection[1]
        if #selection~=1 or not physical(road) or not road:IsDescendantOf(workspace) or road.CFrame.UpVector.Y<.999 then
            return ask('Which straight, level road part should I use?')
        end
        if q.road and clean(road.Name)~=q.road then return ask('Which selected road matches that name?') end
        bind(road,road.Size,road.CFrame)
        local w,d=road.Size.X,road.Size.Z
        local margin=math.sqrt(size.X^2+size.Z^2)/2+.3
        -- Leave the ends of the road clear for junctions.
        local span=math.max(w,d)-2*math.min(math.min(w,d),math.max(w,d)*.1)
        if math.min(w,d)<margin*2 or span/q.count<margin*2 then return ask('How many lamps will fit without overlap?') end
        for i=1,q.count do
            local along=span*((i-.5)/q.count-.5)
            local pos=road.CFrame*(if w<d then v(w/2-margin,road.Size.Y/2,along) else v(along,road.Size.Y/2,d/2-margin))
            local hit=ground(pos,{})
            if not hit or hit.Instance~=road or not place(road.Parent,CFrame.new(hit.Position+v(0,size.Y/2,0))*road.CFrame.Rotation*offset) then
                return ask('A lamp would overlap or miss the road. Which clear road should I use?')
            end
            if i%8==0 then task.wait() end
        end
        note=('%d anchored lamps on one edge of %s. Left road and %s unchanged.'):format(#places,road:GetFullName(),source:GetFullName())
    else
        for _,old in workspace:GetDescendants() do
            if old:IsA('Model') and clean(old.Name)==q.old then
                if not inspect(old) or #places>=200 then return ask('Which smaller set of script-free models should I replace?') end
                local pose=old:GetPivot()
                local center=(pose*offset:Inverse()).Position
                local bottom=center-v(0,size.Y/2,0)
                local hit=ground(bottom,{old})
                if not hit or (hit.Position-bottom).Magnitude>.04 or not place(old.Parent,pose,old) then
                    return ask('A replacement would float or overlap at its old pivot. Which matching model should I use?')
                end
                if #places%8==0 then task.wait() end
            end
        end
        if #places==0 then return ask('What is the exact old model name in Workspace?') end
        note=('Replace %d %s models in Workspace with anchored copies of %s. Left pivots, facing and source unchanged.'):format(#places,places[1].old.Name,source:GetFullName())
    end
    apply=function()
        assert(scripts(source)==0)
        for _,p in places do
            local copy=source:Clone()
            assert(scripts(copy)==0)
            for _,child in copy:GetDescendants() do if physical(child) then field(child,'Anchored',true) end end
            copy:PivotTo(p.pose)
            field(copy,'Parent',p.parent)
            local got=copy:GetPivot()
            assert((got.Position-p.pose.Position).Magnitude<.001 and got.LookVector:Dot(p.pose.LookVector)>.999)
            if p.old then field(p.old,'Parent',nil) end
        end
    end
elseif op=='anchor' then
    local root=named(workspace:GetDescendants(),function(o) return o:IsA('Folder') or o:IsA('Model') end)
    if not root then return ask('Under which single folder or model should I anchor loose parts?') end
    bind(root)
    local fixed,locked=0,0
    for i,p in root:GetDescendants() do
        if physical(p) then
            if p.Anchored then fixed+=1
            elseif p.Locked then locked+=1
            else change(p,'Anchored',true) end
        end
        if i%300==0 then task.wait();lastYield=os.clock() end
    end
    note=('Anchor %d loose parts under %s. Left %d anchored, %d locked and everything outside it alone.'):format(#writes,root:GetFullName(),fixed,locked)
elseif op=='clean' then
    local base=unique(workspace:GetChildren(),function(o) return physical(o) and clean(o.Name)=='baseplate' end)
    if not base or not base.Anchored or base.CFrame.UpVector.Y<.999 then return ask('Which level baseplate marks the bottom of the map?') end
    bind(base,base.CFrame,base.Size)
    local y=base.CFrame.Position.Y-base.Size.Y/2-8
    local examples={}
    for _,p in workspace:GetChildren() do
        if p:IsA('Part') and not p.Anchored and not p.Locked and p.CFrame.Position.Y+p.Size.Magnitude/2<y
            and not clean(p.Name):find('basement') and not clean(p.Name):find('underground')
            and #p:GetChildren()==0 and #p:GetConnectedParts(true)==0 then
            if #examples<3 then table.insert(examples,p.Name) end
            bind(p,p.CFrame,p.Size)
            change(p,'Parent',nil)
        end
    end
    note=('Remove %d loose, isolated Workspace parts below Y %.1f (including %s). Left basement folders, models, locked and anchored parts alone.'):format(#writes,y,table.concat(examples,', '))
elseif op=='night' then
    local light=game:GetService('Lighting')
    change(light,'ClockTime',0)
    change(light,'Brightness',1)
    change(light,'Ambient',Color3.fromRGB(24,31,50))
    change(light,'OutdoorAmbient',Color3.fromRGB(51,65,96))
    note='Change 1 service: Lighting to midnight, brightness 1, cool low ambient. Left geometry and scripts alone. Undo restores daylight; no separate file.'
elseif op=='sign' or op=='guide' then
    local world=workspace:GetDescendants()
    local spawn=unique(world,function(o) return o:IsA('SpawnLocation') end)
    if not spawn then return ask('Which single spawn should I use?') end
    bind(spawn,spawn.CFrame)
    if op=='sign' then
        local sign=named(world,function(o) return physical(o) and clean(o.Name):match('sign$') end,'sign')
        if not sign then return ask('Which sign should I enlarge?') end
        local face=unique(sign:GetChildren(),function(o) return o:IsA('SurfaceGui') end)
        local label=face and unique(face:GetChildren(),function(o) return o:IsA('TextLabel') end)
        local eye=spawn.CFrame.Position+v(0,5,0)
        local line=sign.CFrame.Position-eye
        local hit=workspace:Raycast(eye,line)
        if not label or not hit or hit.Instance~=sign or math.abs(sign.CFrame.LookVector:Dot(line.Unit))<.8 then return ask('Which unobstructed sign with a single text face should I use?') end
        local front=sign.CFrame.LookVector:Dot(line.Unit)<0
        if face.Face~=(if front then Enum.NormalId.Front else Enum.NormalId.Back) then return ask('Which sign faces spawn?') end
        local h=math.max(sign.Size.Y*1.5,line.Magnitude*.09)
        local size=v(math.max(sign.Size.X*1.5,h*.65*#label.Text),h,sign.Size.Z)
        if not vacancy(sign.CFrame,size,{sign}) then return ask('Where is there room for the larger sign?') end
        bind(sign,sign.CFrame);bind(face,face.Face);bind(label,label.Text)
        change(sign,'Size',size)
        change(label,'TextScaled',true);change(label,'TextColor3',Color3.fromRGB(255,250,223))
        change(label,'BackgroundColor3',Color3.fromRGB(22,34,43));change(label,'BackgroundTransparency',0)
        note='Enlarge 1 sign and scale its high-contrast label: '..sign:GetFullName()..'. Clear ray from spawn. Left wording and position alone.'
    else
        local goal=named(world,function(o) return physical(o) and o~=spawn end)
        if not goal then return ask('Which single destination part should the arrows point to?') end
        bind(goal,goal.CFrame)
        local a,b=spawn.CFrame.Position,goal.CFrame.Position
        local line=v(b.X-a.X,0,b.Z-a.Z)
        local n=math.floor(line.Magnitude/10)
        if n<2 or n>80 then return ask('Which shorter route should I mark?') end
        local poses={}
        for i=1,n do
            local at=a+line*(i/(n+1))
            local hit=ground(at,{})
            if not hit or math.abs(hit.Position.Y-at.Y)>1.5 or not vacancy(CFrame.new(hit.Position+v(0,3,0)),v(5,6,5),{}) then
                return ask('The direct route is blocked. Which waypoint should I go through?')
            end
            local p=hit.Position+v(0,.06,0)
            table.insert(poses,CFrame.lookAt(p,p+line))
            if i%8==0 then task.wait() end
        end
        note=('Add %d nonblocking ground arrows from %s to %s. Left terrain, spawn and destination alone.'):format(n,spawn:GetFullName(),goal:GetFullName())
        apply=function()
            local folder=Instance.new('Folder');folder.Name='Directions to '..goal.Name
            for _,pose in poses do
                for _,side in {-1,1} do
                    local part=Instance.new('Part')
                    part.Name='Arrow';part.Size=v(.55,.12,2.5);part.Color=Color3.fromRGB(255,204,55);part.Material=Enum.Material.Neon
                    part.CFrame=pose*CFrame.new(side*.92,0,0)*CFrame.Angles(0,side*math.pi/4,0)
                    part.Anchored=true;part.CanCollide=false;part.CanTouch=false;part.CanQuery=false
                    field(part,'Parent',folder)
                end
            end
            field(folder,'Parent',workspace)
        end
    end
elseif op=='fit' or op=='style' then
    local gui=game:GetService('StarterGui')
    if op=='fit' then
        local frame=named(gui:GetDescendants(),function(o) return o:IsA('Frame') end,'window')
        if not frame or not frame.Parent:IsA('ScreenGui') or frame.Parent.ScreenInsets~=Enum.ScreenInsets.CoreUISafeInsets then return ask('Which top-level window uses the core safe area?') end
        local buttons={}
        for _,o in frame:GetChildren() do
            if o:IsA('GuiButton') then table.insert(buttons,o)
            elseif not o:IsA('UICorner') then return ask('Which simple button panel should I resize?') end
        end
        if #buttons<1 or #buttons>5 then return ask('Which smaller panel should I fit without scrolling?') end
        table.sort(buttons,function(a,b) return a.Position.Y.Scale*500+a.Position.Y.Offset<b.Position.Y.Scale*500+b.Position.Y.Offset end)
        bind(frame.Parent,frame.Parent.ScreenInsets)
        change(frame,'AnchorPoint',Vector2.new(.5,.5));change(frame,'Position',UDim2.new(.5,0,.5,0))
        change(frame,'Size',UDim2.new(.22,184,0,#buttons*56+16))
        for i,b in buttons do
            change(b,'AnchorPoint',Vector2.new(0,0));change(b,'Position',UDim2.new(0,12,0,12+(i-1)*56))
            change(b,'Size',UDim2.new(1,-24,0,48))
        end
        note=('Center %s inside the safe area on all sizes; %d buttons, 48 pixels tall. Left labels and other windows alone.'):format(frame:GetFullName(),#buttons)
    else
        local donor=selection[1]
        if #selection~=1 or not donor:IsA('TextButton') or not donor:IsDescendantOf(gui) then return ask('Which single text button in StarterGui should I copy from?') end
        local count=0
        local corner=donor:FindFirstChildOfClass('UICorner')
        if corner then bind(corner,corner.CornerRadius) end
        local props={'BackgroundColor3','BackgroundTransparency','TextColor3','TextTransparency','FontFace','TextSize','BorderSizePixel'}
        for _,key in props do bind(donor,key,donor[key]) end
        if q.sample and clean(donor.Name):gsub('button$','')~=q.sample then return ask('Which selected button matches that name?') end
        local scope=if q.panel then donor.Parent else gui
        bind(scope)
        for _,o in scope:GetDescendants() do
            if o:IsA('GuiButton') and o~=donor then
                local other=o:FindFirstChildOfClass('UICorner')
                if not o:IsA('TextButton') or (corner==nil)~=(other==nil) then return ask('Which buttons have matching text and corner controls?') end
                local n=#writes
                for _,key in props do change(o,key,donor[key]) end
                if corner then change(other,'CornerRadius',corner.CornerRadius) end
                if #writes>n then count+=1 end
            end
        end
        note=('Match %d buttons in %s to %s (colors, font, border and corners). Left source, labels, sizes and positions alone.'):format(count,scope:GetFullName(),donor:GetFullName())
    end
else return 'TP:moved' end
if not apply and #writes==0 then return ask('No eligible changes. Which other target should I check?') end
if #writes>10000 then return ask('Which smaller group should I edit first?') end
local function validate()
    if not localEdit() then return false end
    for o,id in checked do
        if identity(o)~=id then return false end
        breathe()
    end
    for _,row in writes do if row[1][row[2]]~=row[3] then return false end end
    return true
end
for o in checked do
    if not safe(o) then return ask('Which unlocked, unpackaged objects should I use?') end
    breathe()
end
local bytes=game:GetService('EncodingService'):ComputeStringHash(table.concat(keys,'\1')..note,Enum.HashAlgorithm.Sha256)
local bound=bytes:gsub('.',function(c) return ('%02x'):format(string.byte(c)) end)
if not q.expected then return 'TP:'..http:JSONEncode({bound=bound,note=note}) end
if q.expected~=bound or not validate() or not localEdit() then return 'TP:moved' end
local history=game:GetService('ChangeHistoryService')
local recording=history:TryBeginRecording(q.mark)
if not recording then return 'TP:busy' end
local ok=pcall(function()
    for i,row in writes do
        assert(row[1][row[2]]==row[3] and identity(row[1])==checked[row[1]])
        field(row[1],row[2],row[4])
        if i%300==0 then task.wait();assert(localEdit()) end
    end
    if apply then apply() end
    for _,row in writes do assert(row[1][row[2]]==row[4]) end
end)
history:FinishRecording(recording,if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
if not ok then return 'TP:failed' end
local available,mark=history:GetCanUndo()
return if available and mark==q.mark then 'TP:OK' else 'TP:history'
