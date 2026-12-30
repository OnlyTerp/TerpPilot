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
    local lights,code=0,0
    for i,o in workspace:GetDescendants() do
        if o:IsA('Light') then lights+=1
        elseif o:IsA('LuaSourceContainer') then code+=1
        elseif o:IsA('BasePart') and not o:IsA('Terrain') then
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
    local counts=('Workspace: %d parts, %d unanchored (%d in %s), %d collidable, %d meshes, %d lights, %d scripts including modules.'):format(total,loose,largest,where,colliders,meshes,lights,code)
    return report(if q.counts then counts else counts..' Physics is a candidate, not a measured cause. Compare Physics and render time in MicroProfiler. Nothing changed.')
end
local function localEdit()
    return game.GameId==0 and game.PlaceId==0 and not game:GetService('RunService'):IsRunning()
end
if not localEdit() then return 'TP:local' end
local function named(list, class, suffix)
    return unique(list,function(o)
        if not class(o) then return false end
        local n=clean(o.Name)
        local stem=suffix and n:match('^(.+)'..suffix..'$')
        return table.find(q.words,n) or stem and table.find(q.words,stem)
    end)
end
local function choose(question,list,accept)
    local names={}
    for _,o in list do
        if accept(o) then
            local name=o:GetFullName():gsub('[%c?]',' '):sub(1,90)
            if not table.find(names,name) then table.insert(names,name) end
            if #names==4 then break end
        end
    end
    table.sort(names)
    return ask(question..(if #names>0 then ' ('..table.concat(names,', ')..')' else '')..'?')
end
local function physical(o) return o:IsA('BasePart') and not o:IsA('Terrain') end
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
local function matches(got,want)
    return got==want or type(want)=='number' and math.abs(got-want)<.00001
end
local function field(o,key,value)
    o[key]=value
    assert(matches(o[key],value))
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
    if hit and hit.Normal.Y>.99 and hit.Material~=Enum.Material.Water and hit.Instance.Anchored and hit.Instance.CanCollide then
        bind(hit.Instance,hit.Position,hit.Normal,hit.Material)
        return hit
    end
end
local function supported(box,size,ignore)
    local base=box.Position-v(0,size.Y/2,0)
    for _,sx in {-1,1} do
        for _,sz in {-1,1} do
            local hit=ground(base+box.RightVector*(sx*size.X/2)+box.LookVector*(sz*size.Z/2),ignore)
            if not hit or math.abs(hit.Position.Y-base.Y)>.04 then return false end
        end
    end
    return true
end
-- Reserve a character-width bypass, including low paths and noncolliding
-- door/sign markers. The ground under a new object cannot itself be a way.
local function clearSite(box,size,hit,ignore)
    local p=hit.Instance
    while p and p~=workspace do
        local name=clean(p.Name)
        if p:IsA('SpawnLocation') or name:find('path') or name:find('road') or name:find('walk')
            or name:find('door') or name:find('spawn') or name:find('sign') or name:find('trail') then return false end
        p=p.Parent
    end
    table.insert(ignore,hit.Instance)
    local h=math.max(8,size.Y)
    return vacancy(box+v(0,(h-size.Y)/2-.1,0),v(size.X+8,h+.2,size.Z+8),ignore)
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
        if #selection~=1 or not physical(road) or not road:IsDescendantOf(workspace) or road.CFrame.UpVector.Y<.999
            or clean(road.Name)=='part' or clean(road.Name)=='model' then
            return choose('Which straight, level road part should I use',workspace:GetDescendants(),function(o)
                return physical(o) and clean(o.Name):find('road')
            end)
        end
        if q.road and clean(road.Name)~=q.road then return ask('Which selected road matches that name?') end
        local w,d=road.Size.X,road.Size.Z
        if not road.Anchored or not road.CanCollide or w==d or offset.LookVector.Z>-.999 or offset.UpVector.Y<.999 then
            return ask('Which fixed road and upright lamp with a forward pivot should I use?')
        end
        bind(road,road.Size,road.CFrame)
        local count=q.count/(if q.both then 2 else 1)
        local across=if w<d then road.CFrame.RightVector else -road.CFrame.LookVector
        local along=if w<d then -road.CFrame.LookVector else road.CFrame.RightVector
        local center=road.CFrame.Position+v(0,road.Size.Y/2,0)
        local pitch=(math.max(w,d)-12)/count
        if pitch<size.X+4 then return ask('How many lamps will fit with walking space between them?') end
        -- End junctions may carry the spawn or the destination itself.
        local run=math.max(w,d)-2*math.min(w,d)
        if run<=0 or not vacancy(CFrame.new(center+v(0,2.5,0))*road.CFrame.Rotation,
            if w<d then v(w,5,run) else v(run,5,d),{road}) then
            return ask('Which clear stretch of road should I use?')
        end
        local function row(side)
            local outward=across*side
            local start=#places
            for i=1,count do
                local pos=center+along*((i-(count+1)/2)*pitch)+outward*(math.min(w,d)/2+size.Z/2+4.25)
                local hit=ground(pos,{})
                if not hit or math.abs(hit.Position.Y-pos.Y)>1.5 then break end
                local base=hit.Position
                local bounds=CFrame.lookAt(base,base-outward)+v(0,size.Y/2,0)
                if not clearSite(bounds,size,hit,{road}) then break end
                if not supported(bounds,size,{}) or not place(road.Parent,bounds*offset) then break end
                breathe()
            end
            if #places==start+count then return true end
            while #places>start do table.remove(places) end
            return false
        end
        local first=row(1)
        if (q.both and not first) or ((q.both or not first) and not row(-1)) then
            return ask('A verge is blocked or unsupported. Which clear stretch of road should I use?')
        end
        local sides=if q.both then 'both sides' else 'one side'
        note=('%d anchored lamps beside %s, facing the road from %s. Left road and %s unchanged.'):format(#places,road:GetFullName(),sides,source:GetFullName())
    else
        local scope=workspace
        if q.front then
            local current=selection[1]
            if #selection~=1 or not current:IsDescendantOf(workspace)
                or not (current:IsA('Model') or current:IsA('Folder')) or clean(current.Name)==q.old then
                return choose('Which group of trees should I replace',workspace:GetChildren(),function(o)
                    return o:IsA('Model') or o:IsA('Folder')
                end)
            end
            scope=current
            bind(scope)
        end
        for _,old in scope:GetDescendants() do
            if old:IsA('Model') and clean(old.Name)==q.old then
                if not inspect(old) or #places>=200 then return ask('Which smaller set of script-free models should I replace?') end
                -- A custom pivot need not be at the foot of either model.
                local original,extent=old:GetBoundingBox()
                local bottom=original.Position-v(0,extent.Y/2,0)
                local bounds=original+v(0,(size.Y-extent.Y)/2,0)
                local pose=bounds*offset
                local pivot=old:GetPivot()
                local same=(pose.Position-pivot.Position).Magnitude<.001
                if same then pose=pivot end
                local hit=ground(bottom,{old})
                if original.UpVector.Y<.999 or pose.LookVector:Dot(pivot.LookVector)<.999
                    or (q.pivot and not same)
                    or not hit or (hit.Position-bottom).Magnitude>.04 or not supported(bounds,size,{old})
                    or not clearSite(bounds,size,hit,{old}) or not place(old.Parent,pose,old) then
                    return ask('A replacement would shift, float or overlap. Which matching model should I use?')
                end
                if #places%8==0 then task.wait() end
            end
        end
        if #places==0 then return ask('What is the exact old model name in Workspace?') end
        note=('Replace %d %s models in %s with anchored copies of %s. Left base positions, facing and source unchanged.'):format(#places,places[1].old.Name,scope:GetFullName(),source:GetFullName())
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
    local function group(o) return o:IsA('Folder') or o:IsA('Model') end
    local list=workspace:GetDescendants()
    local root=named(list,group)
    if q.front then
        local current=selection[1]
        if #selection~=1 or not group(current) or not current:IsDescendantOf(workspace) or (root and current~=root) then
            return choose('Which group should I anchor',workspace:GetChildren(),group)
        end
        root=current
    end
    if not root then return choose('Which group should I anchor',workspace:GetChildren(),group) end
    bind(root)
    local fixed,locked=0,0
    for i,p in root:GetDescendants() do
        if p:IsA('Constraint') or p:IsA('JointInstance') or p:IsA('BodyMover') then
            return ask('This includes a mechanism. Which stationary group should I anchor?')
        elseif physical(p) then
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
    if q.front and #selection==0 then
        return choose('Which loose parts below the map should I remove',workspace:GetChildren(),function(p)
            return p:IsA('Part') and not p.Anchored and p.CFrame.Position.Y<y
        end)
    end
    for _,p in (if q.front then selection else workspace:GetChildren()) do
        if p.Parent==workspace and p:IsA('Part') and not p.Anchored and not p.Locked and p.CFrame.Position.Y+p.Size.Magnitude/2<y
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
    change(light,'ClockTime',q.clock)
    change(light,'Brightness',q.brightness)
    change(light,'Ambient',Color3.fromRGB(24,31,50))
    change(light,'OutdoorAmbient',Color3.fromRGB(51,65,96))
    note=('Change 1 service: Lighting ClockTime %s, brightness %s, cool low ambient. Left geometry and scripts alone. Undo restores previous lighting; no separate file.'):format(q.clock,q.brightness)
elseif op=='sign' or op=='guide' then
    local world=workspace:GetDescendants()
    local spawn=unique(world,function(o) return o:IsA('SpawnLocation') end)
    if not spawn then return ask('Which single spawn should I use?') end
    bind(spawn,spawn.CFrame)
    if op=='sign' then
        local function board(o) return physical(o) and clean(o.Name):match('sign$') end
        local sign=named(world,board,'sign')
        if q.front then
            local current=selection[1]
            if #selection==1 and board(current) and current:IsDescendantOf(workspace) and (current==sign or (not sign and q.unnamed)) then
                sign=current
            else sign=nil end
        end
        if not sign then return choose('Which sign should I enlarge',world,board) end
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
        -- Keep the center if possible. Over a walkway, grow upward from the
        -- existing lower edge instead, without lowering the head clearance.
        local floor=spawn.CFrame.Position.Y-spawn.Size.Y/2
        local drop=math.max(0,sign.CFrame.Position.Y-size.Y/2-floor+.25)
        local function clear(width)
            return vacancy(sign.CFrame-v(0,drop/2,0),v(width,h+drop,size.Z),{sign})
        end
        local full=size
        local mount=sign.CFrame
        local fixed='center'
        while size.X>sign.Size.X and not clear(size.X) do size=v(size.X*.9,h,size.Z) end
        if size.X<=sign.Size.X or size.X<line.Magnitude*.035*#label.Text then
            size=full
            mount+=v(0,(h-sign.Size.Y)/2,0)
            local sight=workspace:Raycast(eye,mount.Position-eye)
            if mount.UpVector.Y<.999 or mount.Position.Y-h/2-floor<5.25 or not vacancy(mount,size+v(0,10.5,0),{sign})
                or (sight and sight.Instance~=sign) then
                return ask('Where is there room for a legible sign clear of the road?')
            end
            fixed='lower edge'
        end
        bind(sign,sign.CFrame);bind(face,face.Face);bind(label,label.Text)
        change(sign,'Size',size)
        if fixed=='lower edge' then change(sign,'CFrame',mount) end
        change(label,'TextScaled',true);change(label,'TextColor3',Color3.fromRGB(255,250,223))
        change(label,'BackgroundColor3',Color3.fromRGB(22,34,43));change(label,'BackgroundTransparency',0)
        note='Enlarge 1 sign and scale its high-contrast label: '..sign:GetFullName()..'. Clear ray from spawn. Left wording and '..fixed..' fixed.'
    else
        local goal=named(world,function(o) return physical(o) and o~=spawn end)
        if not goal then return ask('Which single destination part should the arrows point to?') end
        bind(goal,goal.CFrame)
        local a,b=spawn.CFrame.Position,goal.CFrame.Position
        local line=v(b.X-a.X,0,b.Z-a.Z)
        local n=math.floor(line.Magnitude/10)
        if n<2 or n>80 then return ask('Which shorter route should I mark?') end
        local poses={}
        -- Check the walk between the markers too, not just the arrow centers.
        local steps=(n+1)*4
        local previous=a
        for i=1,steps-1 do
            local at=a+line*(i/steps)
            local hit=ground(at,{spawn,goal})
            if not hit or math.abs(hit.Position.Y-previous.Y)>1 or math.abs(hit.Position.Y-at.Y)>1.5
                or not supported(CFrame.new(hit.Position),v(4,0,4),{spawn,goal})
                or not vacancy(CFrame.new(hit.Position+v(0,3,0)),v(5,6,5),{spawn,goal}) then
                return ask('The direct route is blocked. Which waypoint should I go through?')
            end
            if i%4==0 then
                local p=hit.Position+v(0,.06,0)
                if not vacancy(CFrame.new(p),v(5,.12,5),{}) then return ask('Which clear route should I mark?') end
                table.insert(poses,CFrame.lookAt(p,p+line))
            end
            previous=hit.Position
            breathe()
        end
        note=('Add %d nonblocking ground arrows from %s to %s. Left terrain, spawn and destination alone.'):format(n,spawn:GetFullName(),goal:GetFullName())
        apply=function()
            local folder=Instance.new('Folder');folder.Name='Directions to '..goal.Name
            for _,pose in poses do
                for _,side in {-1,1} do
                    local part=Instance.new('Part')
                    part.Name='Arrow';part.Size=v(.4,.12,2.15);part.Color=Color3.fromRGB(255,204,55);part.Material=Enum.Material.Neon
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
        local function panel(o) return o:IsA('Frame') and o.Parent:IsA('ScreenGui') end
        local list=gui:GetDescendants()
        local frame=named(list,panel,'window')
        if q.front then
            local current=selection[1]
            if current and current:IsA('GuiButton') then current=current.Parent end
            if #selection~=1 or not panel(current) or not current:IsDescendantOf(gui)
                or (current~=frame and (frame or not q.unnamed)) then
                return choose('Which window should I fit',list,panel)
            end
            frame=current
        end
        if not frame or frame.Parent.ScreenInsets~=Enum.ScreenInsets.CoreUISafeInsets then return choose('Which top-level window uses the core safe area',list,panel) end
        local buttons={}
        for _,o in frame:GetChildren() do
            if o:IsA('GuiButton') then table.insert(buttons,o)
            elseif not o:IsA('UICorner') then return ask('Which simple button panel should I resize?') end
        end
        if #buttons<1 or #buttons>5 then return ask('Which smaller panel should I fit without scrolling?') end
        table.sort(buttons,function(a,b) return a.Position.Y.Scale*500+a.Position.Y.Offset<b.Position.Y.Scale*500+b.Position.Y.Offset end)
        bind(frame.Parent,frame.Parent.ScreenInsets)
        change(frame,'AnchorPoint',Vector2.new(.5,.5));change(frame,'Position',UDim2.new(.5,0,.5,0))
        local height=q.height or 48
        local stride=height+8
        change(frame,'Size',UDim2.new(.22,184,0,#buttons*stride+16))
        for i,b in buttons do
            change(b,'AnchorPoint',Vector2.new(0,0));change(b,'Position',UDim2.new(0,12,0,12+(i-1)*stride))
            change(b,'Size',UDim2.new(1,-24,0,height))
        end
        note=('Center %s inside the safe area on all sizes; %d buttons, %d pixels tall. Left labels and other windows alone.'):format(frame:GetFullName(),#buttons,height)
    else
        local donor=selection[1]
        if #selection~=1 or not donor:IsA('TextButton') or not donor:IsDescendantOf(gui) then
            return choose('Which window contains the button to copy from',gui:GetDescendants(),function(o)
                return o:IsA('Frame') and o.Parent:IsA('ScreenGui')
            end)
        end
        local count=0
        local corner=donor:FindFirstChildOfClass('UICorner')
        if corner then bind(corner,corner.CornerRadius) end
        local props={'BackgroundColor3','BackgroundTransparency','TextColor3','TextTransparency','FontFace','TextSize','BorderSizePixel'}
        for _,key in props do bind(donor,key,donor[key]) end
        if q.sample and clean(donor.Name):gsub('button$','')~=q.sample then return ask('Which selected button matches that name?') end
        local scope=if q.panel then donor.Parent else gui
        bind(scope)
        local targets=if q.panel then scope:GetChildren() else scope:GetDescendants()
        for _,o in targets do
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
    for _,row in writes do assert(matches(row[1][row[2]],row[4])) end
end)
history:FinishRecording(recording,if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
if not ok then return 'TP:failed' end
local available,mark=history:GetCanUndo()
return if available and mark==q.mark then 'TP:OK' else 'TP:history'
