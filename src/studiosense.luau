-- Look at an existing place, measure a few bound changes, make them in one recording.
-- Names and layout only: no script source is read and nothing in the place is run.
local running = game:GetService('RunService')
if running:IsRunning() then return 'TP:playing' end
local http, light = game:GetService('HttpService'), game:GetService('Lighting')
local gui, store = game:GetService('StarterGui'), game:GetService('ServerStorage')
local selection = game:GetService('Selection'):Get()
local v = Vector3.new
local SCREENS = {{'phone', 288, 512}, {'tablet', 744, 963}, {'PC', 1280, 684}}
local function reply(t) return 'TP:'..http:JSONEncode(t) end
local function quote(name) return http:JSONEncode(name) end
local function localEdit() return game.GameId==0 and game.PlaceId==0 and not running:IsRunning() end
local lastYield = os.clock()
local function breathe()
    if os.clock()-lastYield>.005 then task.wait();lastYield=os.clock() end
end
local function round(n) return math.floor(n*10+.5)/10 end
local function clean(name) return (name:lower():gsub('[^%a%d]','')) end
local function tokens(name)
    local list = {}
    for w in name:gsub('(%l)(%u)','%1 %2'):gsub('(%a)(%d)','%1 %2'):lower():gmatch('%a+') do table.insert(list,w) end
    return list
end
local function physical(o) return o:IsA('BasePart') and not o:IsA('Terrain') end
local function container(o) return o:IsA('Folder') or o:IsA('Model') end
local function mechanism(o) return o:IsA('Constraint') or o:IsA('JointInstance') or o:IsA('BodyMover') end
local function moves(p) return not p.Anchored and p:FindFirstChildWhichIsA('Constraint',true)~=nil end
local function safe(o)
    if physical(o) and o.Locked then return false end
    while o and o~=game do
        if clean(o.Name)=='packages' or o:FindFirstChildOfClass('PackageLink') then return false end
        o = o.Parent
    end
    return true
end
local function scripts(root)
    local n = 0
    for _,o in root:GetDescendants() do if o:IsA('LuaSourceContainer') then n += 1 end end
    return n
end
local function bounds(o)
    if o:IsA('BasePart') then return o.CFrame,o.Size end
    return o:GetBoundingBox()
end
local WAY = {}
for w in ('road street path bridge avenue lane walk walkway sidewalk pavement crosswalk trail track aisle corridor hallway'):gmatch('%a+') do WAY[w] = true end
local DRIVE = {road=true,street=true,avenue=true,lane=true,track=true}
local function kindOfWay(o, set)
    while o and o~=workspace do
        for _,t in tokens(o.Name) do if (set or WAY)[t] then return true end end
        o = o.Parent
    end
    return false
end

-- ---- floors and room ---------------------------------------------------------
local function cast(at, down, ignore)
    local params = RaycastParams.new()
    params.FilterDescendantsInstances = ignore
    params.RespectCanCollide = true
    local hit = workspace:Raycast(at,v(0,-down,0),params)
    if hit and hit.Normal.Y>.99 and hit.Material~=Enum.Material.Water and hit.Position.Y<at.Y-.001 then return hit end
end
local function within(box, size, ignore)
    local params = OverlapParams.new()
    params.FilterDescendantsInstances = ignore
    params.RespectCanCollide = true
    return workspace:GetPartBoundsInBox(box,size-v(.02,.02,.02),params)
end
local function level(box, width, depth, y, ignore, tolerance)
    for _,x in {-1,0,1} do
        for _,z in {-1,0,1} do
            local p = box.Position+box.RightVector*(x*width/2)+box.LookVector*(z*depth/2)
            local hit = cast(v(p.X,y+1,p.Z),1.5,ignore)
            if not hit or not hit.Instance.Anchored or math.abs(hit.Position.Y-y)>(tolerance or .04) then return false end
        end
    end
    return true
end

-- ---- the middle line of a road, also of one made of many pieces -----------------
local function course(o)
    local slabs = {}
    for _,p in (if physical(o) then {o} else o:GetDescendants()) do
        if physical(p) and p.Anchored and p.CanCollide and p.CFrame.UpVector.Y>.999
            and p.Size.Y<=3 and math.min(p.Size.X,p.Size.Z)>=5 then table.insert(slabs,p) end
        if #slabs>400 then return end
    end
    if #slabs==0 then return end
    local width = 0
    if #slabs==1 then
        local p = slabs[1]
        local long = p.Size.Z>=p.Size.X
        local along = if long then p.CFrame.LookVector else p.CFrame.RightVector
        local half = math.max(p.Size.X,p.Size.Z)/2
        local mid = p.CFrame.Position+v(0,p.Size.Y/2,0)
        return {points={mid-along*half,mid+along*half},width=math.min(p.Size.X,p.Size.Z),length=half*2,slabs=slabs}
    end
    local middle = v(0,0,0)
    for _,p in slabs do middle += p.CFrame.Position/#slabs end
    table.sort(slabs,function(a,b)
        local x,y = (a.CFrame.Position-middle).Magnitude,(b.CFrame.Position-middle).Magnitude
        return if math.abs(x-y)>.01 then x>y else a.CFrame.Position.Z>b.CFrame.Position.Z
    end)
    local left, order = table.clone(slabs), {}
    local now = table.remove(left,1)
    while now do
        table.insert(order,now)
        local best, at = 1e9, nil
        for i,p in left do
            local d = (p.CFrame.Position-now.CFrame.Position).Magnitude
            if d<best then best,at = d,i end
        end
        if not at or best>2.2*math.max(now.Size.X,now.Size.Z) then break end
        now = table.remove(left,at)
    end
    if #order<#slabs*.8 then return end
    local points, length = {}, 0
    for _,p in order do table.insert(points,p.CFrame.Position+v(0,p.Size.Y/2,0)) end
    local first,last = points[1]-points[2],points[#points]-points[#points-1]
    table.insert(points,1,points[1]+first/2)
    table.insert(points,points[#points]+last/2)
    for i=2,#points do length += (points[i]-points[i-1]).Magnitude end
    for i,p in order do
        local a = (points[i+2]-points[i])
        a = v(a.X,0,a.Z).Unit
        local across = v(-a.Z,0,a.X)
        width += (math.abs(across:Dot(p.CFrame.RightVector))*p.Size.X+math.abs(across:Dot(p.CFrame.LookVector))*p.Size.Z)/#order
    end
    -- A slab turned a few degrees reads a little wide; the piece itself is what a wheel sees.
    for _,p in order do if math.abs(p.Size.X-width)<2.5 then width = p.Size.X break end end
    return {points=points,width=width,length=length,slabs=order}
end
local function along(line, s)
    for i=2,#line.points do
        local a,b = line.points[i-1],line.points[i]
        local d = (b-a).Magnitude
        if s<=d or i==#line.points then
            local flat = v(b.X-a.X,0,b.Z-a.Z).Unit
            return a+(b-a)*(s/d),flat
        end
        s -= d
    end
end

-- ---- a way on foot over what is really there ------------------------------------
local function walk(from, to, along_, jumps)
    local S, STEP = 2, 2.3
    local start = from.CFrame.Position
    local box, size = bounds(to)
    local ignore = {from,to}
    local open, cost, came, spot, done = {}, {}, {}, {}, {}
    local function push(f, key)
        table.insert(open,{f,key})
        local i = #open
        while i>1 and open[i//2][1]>open[i][1] do open[i//2],open[i] = open[i],open[i//2];i //= 2 end
    end
    local function pop()
        local top = open[1]
        open[1] = open[#open];open[#open] = nil
        local i = 1
        while true do
            local l,m = i*2,i
            if open[l] and open[l][1]<open[m][1] then m = l end
            if open[l+1] and open[l+1][1]<open[m][1] then m = l+1 end
            if m==i then return top end
            open[m],open[i] = open[i],open[m];i = m
        end
    end
    local function away(p)
        local q = box:PointToObjectSpace(p)
        local dx,dz = math.max(math.abs(q.X)-size.X/2,0),math.max(math.abs(q.Z)-size.Z/2,0)
        return math.sqrt(dx*dx+dz*dz)
    end
    local function price(hit)
        local p = hit.Instance
        local rate = if along_ and (p==along_ or p:IsDescendantOf(along_)) or not along_ and p~=workspace and not p:IsA('Terrain') and kindOfWay(p) then 1 else 2
        if physical(p) and math.min(p.Size.X,p.Size.Z)<=40 then
            local q = p.CFrame:PointToObjectSpace(hit.Position)
            local narrow = if p.Size.X<p.Size.Z then math.abs(q.X)/p.Size.X else math.abs(q.Z)/p.Size.Z
            rate *= 1+narrow
        end
        return rate
    end
    local function free(p) return #within(CFrame.new(p+v(0,STEP+1.6,0)),v(2.6,3.2,2.6),ignore)==0 end
    local first = cast(start+v(0,2,0),8,ignore)
    if not first then return end
    local function name(i,j,y) return i..','..j..','..math.floor(y+.5) end
    local root = name(0,0,first.Position.Y)
    cost[root] = 0;spot[root] = {i=0,j=0,at=first.Position,hit=first}
    push(away(first.Position),root)
    local looked, finish = 0, nil
    while #open>0 and looked<16000 do
        local key = pop()[2]
        if not done[key] then
            done[key] = true;looked += 1
            local n = spot[key]
            if away(n.at)<=3 and n.at.Y>=box.Position.Y-size.Y/2-3 and n.at.Y<=box.Position.Y+size.Y/2 then finish = key break end
            for di=-1,1 do for dj=-1,1 do if di~=0 or dj~=0 then
                local reached = false
                for k=1,if jumps then 6 else 1 do
                    if reached then break end
                    local i,j = n.i+di*k,n.j+dj*k
                    local d = S*k*math.sqrt(di*di+dj*dj)
                    if d>12.5 then break end
                    local up,down = if k==1 then STEP else 5,if k==1 then 2.6 else 7
                    local x,z = start.X+i*S,start.Z+j*S
                    local hit = cast(v(x,n.at.Y+up,z),up+down,ignore)
                    if hit then
                        reached = true
                        local other = name(i,j,hit.Position.Y)
                        if not done[other] and free(hit.Position) then
                            local g = cost[key]+d*price(hit)+(if k>1 then 14 else 0)
                            if not cost[other] or g<cost[other] then
                                cost[other] = g;came[other] = key
                                spot[other] = {i=i,j=j,at=hit.Position,hit=hit,jump=k>1}
                                push(g+away(hit.Position),other)
                            end
                        end
                    end
                end
            end end end
            breathe()
        end
    end
    if not finish then return end
    local path = {}
    while finish do table.insert(path,1,spot[finish]);finish = came[finish] end
    return path
end

-- ---- what is there -------------------------------------------------------------
local function screen(ud, w, h) return ud.X.Scale*w+ud.X.Offset,ud.Y.Scale*h+ud.Y.Offset end
local function menuParts(frame, deep)
    local buttons, other = {}, {}
    for _,o in (if deep then frame:GetDescendants() else frame:GetChildren()) do
        if o:IsA('GuiButton') then table.insert(buttons,o)
        elseif o.Parent==frame and not o:IsA('UICorner') then table.insert(other,o.ClassName) end
    end
    table.sort(buttons,function(a,b)
        local _,y = screen(a.Position,300,500);local _,z = screen(b.Position,300,500)
        return y<z
    end)
    return buttons,other
end
local function cutOff(frame, w, h)
    local fw,fh = screen(frame.Size,w,h)
    local x,y = screen(frame.Position,w,h)
    x -= fw*frame.AnchorPoint.X;y -= fh*frame.AnchorPoint.Y
    return math.max(0,-x,-y,x+fw-w,y+fh-h)
end
local function strays()
    local spawn
    for _,o in workspace:GetDescendants() do if o:IsA('SpawnLocation') then spawn = o break end end
    if not spawn then return {} end
    local list, top = {}, spawn.CFrame.Position.Y-8
    for _,p in workspace:GetChildren() do
        if physical(p) and not p.Anchored and not p.Locked and p.CFrame.Position.Y+p.Size.Magnitude/2<top
            and #p:GetChildren()==0 and #p:GetConnectedParts(true)==0 then
            local params = RaycastParams.new()
            params.FilterDescendantsInstances = {p}
            if not workspace:Raycast(p.CFrame.Position,v(0,-3000,0),params) then table.insert(list,p) end
        end
        breathe()
    end
    return list
end
local function hex(c) return c and '#'..c:ToHex() end

if q.op=='look' then
    local said, picked = {}, {}
    for _,w in q.said do said[w] = true end
    for _,o in selection do picked[o] = true end
    local function called(o)
        local c = (clean(o.Name):gsub('%d+$',''))
        if c=='' or c==clean(o.ClassName) or c=='part' then return false end
        if said[c] then return true end
        local all = tokens(o.Name)
        for _,t in all do if not said[t] and not said[(t:gsub('s$',''))] then return false end end
        return #all>0
    end
    local rows, seen = {}, {}
    local function add(kind, o, data)
        -- A set of strays has no representative instance: its first part may be a named thing too.
        if kind~='strays' then
            if seen[o] or #rows>=110 then return end
            seen[o] = true
        end
        data.kind,data.name,data.path,data.key,data.class = kind,o.Name,o:GetFullName(),o:GetDebugId(32),o.ClassName
        for _,s in selection do
            if s==o then data.picked = 'this is what he has selected'
            elseif s:IsDescendantOf(o) then data.picked = 'what he has selected is in here' end
        end
        table.insert(rows,data)
        return data
    end
    local total = {parts=0,loose=0,lights=0,scripts=0,meshes=0,mechanisms=0}
    local world, loose = workspace:GetDescendants(), {}
    local spawns, signs, named, ways, counts = {}, {}, {}, {}, {}
    for i,o in world do
        if o:IsA('Light') then total.lights += 1
        elseif o:IsA('LuaSourceContainer') then total.scripts += 1
        elseif mechanism(o) then total.mechanisms += 1
        elseif physical(o) then
            total.parts += 1
            if o:IsA('MeshPart') then total.meshes += 1 end
            if not o.Anchored then
                total.loose += 1
                local root = o
                while root.Parent~=workspace do root = root.Parent end
                loose[root] = (loose[root] or 0)+1
            end
            if o:IsA('SpawnLocation') then table.insert(spawns,o)
            elseif o:FindFirstChildOfClass('SurfaceGui') then table.insert(signs,o) end
        end
        if (physical(o) or container(o)) and (picked[o] or called(o)) then
            table.insert(named,o)
            counts[o.Name] = (counts[o.Name] or 0)+1
        end
        if (physical(o) or o:IsA('Model')) and #ways<60 then
            local own = false
            for _,t in tokens(o.Name) do own = own or WAY[t] end
            if own and not kindOfWay(o.Parent) then table.insert(ways,o) end
        end
        if i%500==0 then task.wait();lastYield = os.clock() end
    end
    for _,o in spawns do add('spawn',o,{at={round(o.CFrame.Position.X),round(o.CFrame.Position.Y),round(o.CFrame.Position.Z)}}) end
    local eye = spawns[1] and spawns[1].CFrame.Position+v(0,5,0)
    for i,o in signs do
        if i>30 then break end
        local face = o:FindFirstChildOfClass('SurfaceGui')
        local label = face:FindFirstChildOfClass('TextLabel')
        if label then
            add('sign',o,{text=label.Text,size={round(o.Size.X),round(o.Size.Y)},letters=hex(label.TextColor3),backing=hex(label.BackgroundColor3),
                letters_fill_the_board=label.TextScaled,from_spawn=eye and round((o.CFrame.Position-eye).Magnitude)})
        end
    end
    local function stats(o)
        local n = {parts=0,loose=0,locked=0,mechanisms=0}
        for i,p in o:GetDescendants() do
            if mechanism(p) then n.mechanisms += 1
            elseif physical(p) then
                n.parts += 1
                if not p.Anchored then n.loose += 1;if p.Locked then n.locked += 1 end end
            end
            if i%500==0 then task.wait();lastYield = os.clock() end
        end
        return n
    end
    for _,o in selection do
        if physical(o) or o:IsA('Model') then
            if o:IsDescendantOf(workspace) and not table.find(ways,o) then table.insert(ways,1,o) end
        end
    end
    table.sort(ways,function(a,b)
        local x,y = table.find(selection,a)~=nil,table.find(selection,b)~=nil
        if x~=y then return x end
        local _,s = bounds(a);local _,t = bounds(b)
        return math.max(s.X,s.Z)>math.max(t.X,t.Z)
    end)
    for i,o in ways do
        if i>12 then break end
        local line = course(o)
        if line and line.length>=16 then
            add('way',o,{length=round(line.length),width=round(line.width),pieces=#line.slabs})
        end
    end
    -- Things of one name in one place are one row: "12 OldAsh in Grove".
    local groups, models = {}, {}
    for _,o in named do if o:IsA('Model') then models[o] = true end end
    for _,o in named do
        if not seen[o] then
            local inside, parent = false, o.Parent
            while parent and parent~=workspace do
                if models[parent] then inside = true break end
                parent = parent.Parent
            end
            if not inside or picked[o] then
                local id = o.Parent:GetDebugId(32)..'\0'..o.Name..'\0'..o.ClassName
                groups[id] = groups[id] or {}
                table.insert(groups[id],o)
            end
        end
    end
    for _,list in groups do
        local o = list[1]
        local data = {count=#list,total_named=counts[o.Name]}
        if not o:IsA('Folder') then
            local _,size = bounds(o)
            data.size = {round(size.X),round(size.Y),round(size.Z)}
        end
        if container(o) and #list==1 then for k,n in stats(o) do data[k] = n end end
        if #list>1 then
            data.keys = {}
            for _,p in list do
                local chosen = picked[p]
                if chosen then
                    o = p
                    data.selected_count = (data.selected_count or 0)+1
                end
                if chosen or #list<=400 then table.insert(data.keys,p:GetDebugId(32)) end
            end
        end
        add(if container(o) and #list==1 then 'group' else 'thing',o,data)
        -- Do not offer the other members again as individual top-level folders.
        for _,p in list do seen[p] = true end
    end
    local tops = workspace:GetChildren()
    table.sort(tops,function(a,b) return a.Name<b.Name end)
    for _,o in tops do if container(o) and not seen[o] and #rows<60 then add('group',o,stats(o)) end end
    for _,o in store:GetDescendants() do
        if o:IsA('Model') and not o.Parent:IsA('Model') and #rows<90 then
            local _,size = bounds(o)
            add('stored',o,{size={round(size.X),round(size.Y),round(size.Z)},scripts=scripts(o)})
        end
    end
    for _,s in gui:GetChildren() do
        if s:IsA('ScreenGui') then
            for _,f in s:GetChildren() do
                if f:IsA('Frame') and #rows<108 then
                    local buttons, other = menuParts(f,true)
                    local list, cut = {}, {}
                    for _,b in buttons do
                        local fw,fh = screen(f.Size,SCREENS[1][2],SCREENS[1][3])
                        local _,h = screen(b.Size,fw,fh)
                        table.insert(list,{name=b.Name,text=if b:IsA('TextButton') then b.Text else '',key=b:GetDebugId(32),height_on_phone=if b.Parent==f then round(h) else nil,
                            back=hex(b.BackgroundColor3),letters=if b:IsA('TextButton') then hex(b.TextColor3) else nil,picture=b:IsA('ImageButton') or b:FindFirstChildWhichIsA('ImageLabel',true)~=nil,
                            selected=table.find(selection,b)~=nil})
                    end
                    for _,d in SCREENS do cut[d[1]] = round(cutOff(f,d[2],d[3])) end
                    add('menu',f,{buttons=list,other=other,cut_off_pixels=cut,visible=f.Visible~=false})
                end
            end
        end
    end
    add('lighting',light,{ClockTime=light.ClockTime,Brightness=light.Brightness,Ambient=hex(light.Ambient),OutdoorAmbient=hex(light.OutdoorAmbient)})
    local under = strays()
    if #under>0 then
        table.sort(under,function(a,b) return a.Name<b.Name end)
        local data = {count=#under,names={},keys={},matches={}}
        for i,p in under do
            if i<=3 then table.insert(data.names,p.Name) end
            local key = p:GetDebugId(32)
            table.insert(data.keys,key)
            if called(p) or (p.Name:find('%d') and said[clean(p.Name)]) then table.insert(data.matches,{name=p.Name,key=key}) end
        end
        add('strays',under[1],data).name = 'loose parts falling under the map'
    end
    local most, where = 0, nil
    for o,n in loose do if n>most then most,where = n,o end end
    total.most_loose_in = where and {name=where.Name,loose=most}
    local picked = {}
    for _,o in selection do table.insert(picked,o:GetDebugId(32)) end
    return reply({rows=rows,total=total,selection=picked,editable=localEdit()})
end

-- ---- the changes ------------------------------------------------------------------
if not localEdit() then return 'TP:local' end
local function sameSelection(current)
    if #current~=#q.selected then return false end
    for _,o in current do if not table.find(q.selected,o:GetDebugId(32)) then return false end end
    return true
end
if not sameSelection(selection) then return 'TP:moved' end
local objects = {}
for _,root in {workspace,gui,store} do
    for i,o in root:GetDescendants() do
        objects[o:GetDebugId(32)] = o
        if i%500==0 then task.wait();lastYield = os.clock() end
    end
end
objects[light:GetDebugId(32)] = light
local function identity(o) return o:GetFullName()..'\0'..o.ClassName..'\0'..o:GetDebugId(32) end
-- Only the digest crosses the review, even for thousands of parts.
local bound, checked, writes, makes, notes, facts, touched, spots = {}, {}, {}, {}, {}, {}, {}, {}
local made = {}            -- what appears and what goes, for the card: {words}
local extra = 0
local function bind(o, ...)
    local id = checked[o] or identity(o)
    local values = {id}
    for _,value in {...} do table.insert(values,tostring(value)) end
    table.insert(bound,table.concat(values,'\0'))
    checked[o] = id
end
local problem
local function stop(text) problem = problem or text end
local planned = {}
local function change(o, key, value)
    -- Two lines may reach the same object, a building and the district around it.
    local id = o:GetDebugId(32)..key
    if planned[id]~=nil then
        if planned[id]~=value then stop(('I have two different values for %s of %s. Which one counts?'):format(key,o.Name)) end
        return
    end
    planned[id] = if value==nil then false else value
    local previous = o[key]
    bind(o,key,previous,value)
    if previous~=value then table.insert(writes,{o,key,previous,value}) end
end
local function matches(got, want)
    return got==want or type(want)=='number' and math.abs(got-want)<.00001
end
local function field(o, key, value)
    o[key] = value
    assert(matches(o[key],value))
end
local function say(...) table.insert(notes,(...):format(select(2,...))) end
local function pick(key)
    local o = objects[key]
    if o then bind(o) else problem = 'moved' end
    return o
end
local function inspect(model)
    if not model or not model.Archivable or not safe(model) then return stop('Which unlocked model that is no package should I use?') end
    if scripts(model)>0 then return stop(model.Name..' has scripts in it, so I copied nothing. Which model without scripts should I use?') end
    bind(model,model:GetPivot())
    local n = 0
    for _,p in model:GetDescendants() do
        if not p.Archivable or p:IsA('Humanoid') then return stop('Which plain model should I use?') end
        if physical(p) then n += 1;bind(p,p.Size,p.CFrame,p.Anchored,p.Color,p.Transparency) else bind(p) end
    end
    if n==0 then return stop(quote(model.Name)..' contains no parts. Which other model should I use?') end
    return true
end
-- What stands on the floor, and how wide it is there. A lamp stands on its stem, not on its shade.
local function foot(model)
    local box, size = model:GetBoundingBox()
    local bottom, w, d = box.Position.Y-size.Y/2, 0, 0
    for _,p in model:GetDescendants() do
        if physical(p) and p.CFrame.Position.Y-p.Size.Y/2<bottom+.1 then
            local at = box:PointToObjectSpace(p.CFrame.Position)
            w = math.max(w,2*math.abs(at.X)+p.Size.X);d = math.max(d,2*math.abs(at.Z)+p.Size.Z)
        end
    end
    return w,d
end
local function put(source, pose, parent, old)
    local copy = source:Clone()
    assert(scripts(copy)==0)
    for _,p in copy:GetDescendants() do if physical(p) then field(p,'Anchored',true) end end
    copy:PivotTo(pose)
    field(copy,'Parent',parent)
    local got = copy:GetPivot()
    assert((got.Position-pose.Position).Magnitude<.01 and got.LookVector:Dot(pose.LookVector)>.999)
    if old then field(old,'Parent',nil) end
    touched[copy] = true
end
-- Nothing may come so close to its neighbour that nobody gets through any more.
local function pinches(boxes, floor, ignore)
    local list = {}
    for _,b in boxes do
        local low,high = math.max(b[1].Position.Y-b[2].Y/2,floor+.3),math.min(b[1].Position.Y+b[2].Y/2,floor+5)
        if high>low then
            local mid = CFrame.new(b[1].Position.X,(low+high)/2,b[1].Position.Z)*b[1].Rotation
            for _,p in within(mid,v(b[2].X+7,high-low,b[2].Z+7),ignore) do
                if p.CFrame.Position.Y+p.Size.Y/2>floor+1.2 then list[p] = true end
            end
        end
    end
    return list
end
local function solids(model, from, to)
    local list = {}
    for _,p in model:GetDescendants() do
        if physical(p) and p.CanCollide then table.insert(list,{if from then to*from:ToObjectSpace(p.CFrame) else p.CFrame,p.Size}) end
    end
    return list
end
local handlers = {}

function handlers.light(l)
    local o = pick(l.key)
    if not o then return end
    if l.property=='Visible' then
        -- By calculation: the colour of each floor under this light against a night sky.
        local function glow(r,g,b)
            local function f(x) return if x<=.04045 then x/12.92 else ((x+.055)/1.055)^2.4 end
            return .2126*f(r)+.7152*f(g)+.0722*f(b)
        end
        local floors, sky = {}, glow(10/255,15/255,30/255)+.05
        local n = 0
        for _,p in workspace:GetDescendants() do
            if physical(p) and p.CanCollide and p.Transparency<.5 and math.min(p.Size.X,p.Size.Z)>=5 then floors[p.Color:ToHex()] = p.Color;n += 1 end
        end
        local function worst(a)
            local least = 99
            for _,c in floors do least = math.min(least,(glow(c.R*a.R,c.G*a.G,c.B*a.B)+.05)/sky) end
            return least
        end
        local now, new = o.OutdoorAmbient, nil
        for k=20,51 do
            local a = Color3.fromRGB(k*4,k*4.3,k*5)
            if k==20 and worst(now)>=2 then a = now end
            if worst(a)>=2 then new = a break end
        end
        if not new then return stop('Some platforms are too dark to stand out at night. Should I give them another colour?') end
        change(o,'OutdoorAmbient',new)
        say('OutdoorAmbient %s to %s, so that all %d floors and platforms stand out at least 2 to 1 against a night sky. That is calculated, I did not see it in Play.',hex(now),hex(new),n)
        return
    end
    local value = if type(l.value)=='string' then Color3.fromHex(l.value) else l.value
    local old = o[l.property]
    change(o,l.property,value)
    say('Lighting %s %s to %s.',l.property,if type(l.value)=='string' then hex(old) or 'unset' else tostring(round(old)),tostring(l.value))
end

local anchorGroups = {}
function handlers.anchor(l)
    local root = pick(l.key)
    if not root then return end
    local fixed, locked, n = 0, 0, #writes
    local parts = if physical(root) then {root} else root:GetDescendants()
    if not physical(root) then anchorGroups[root] = #parts end
    for i,p in parts do
        if mechanism(p) then return stop(root.Name..' has moving machinery in it. Which part of it stands still?')
        elseif physical(p) then
            if p.Anchored then fixed += 1 elseif p.Locked then locked += 1 else change(p,'Anchored',true) end
        end
        if i%300==0 then task.wait();lastYield = os.clock() end
    end
    say('Anchored %d loose parts under %s. %d there were anchored already%s.',#writes-n,quote(root:GetFullName()),fixed,if locked>0 then ', '..locked..' are locked and still loose' else '')
    if l.group then
        local others = 0
        for _,o in objects do
            if o~=root and o.Name==root.Name and (physical(o) or container(o)) and o:IsDescendantOf(workspace) then others += 1 end
        end
        if others>0 then say('Left %d others called %s as they are.',others,quote(root.Name)) end
    end
end

function handlers.remove(l)
    local still, names, counts = {}, {}, {}
    local under = strays()
    for _,p in under do still[p:GetDebugId(32)] = p end
    for _,key in l.keys do
        local p = still[key]
        if not p then problem = 'moved' return end
        bind(p,p.CFrame,p.Size)
        change(p,'Parent',nil)
        if not counts[p.Name] then table.insert(names,p.Name) end
        counts[p.Name] = (counts[p.Name] or 0)+1
    end
    table.sort(names)
    for i,name in names do
        names[i] = if counts[name]>1 then counts[name]..' called '..quote(name) else quote(name)
    end
    say('Removed %d loose parts under the map: %s. Each has nothing beneath it and hangs on nothing.%s',#l.keys,table.concat(names,', '),
        if #under>#l.keys then (' Left %d other loose parts there.'):format(#under-#l.keys) else '')
end

function handlers.look(l)
    local donor, frame = pick(l.donor), pick(l.key)
    if not donor or not frame then return end
    if not donor:IsA('TextButton') then return stop('Which text button should I copy?') end
    local props = {}
    local sets = {colors={'BackgroundColor3','BackgroundTransparency','TextColor3','TextTransparency'},font={'FontFace','TextSize'},border={'BorderSizePixel'},size={'Size'},corners={}}
    for _,k in l.what do for _,p in sets[k] do table.insert(props,p) end end
    local corner = donor:FindFirstChildOfClass('UICorner')
    if corner then bind(corner,corner.CornerRadius) end
    for _,p in props do bind(donor,p,donor[p]) end
    -- Layout operates on direct children. Appearance also applies inside lists.
    local total, n, square = 0, 0, {}
    local target = if l.target then pick(l.target) else nil
    if l.target and not target then return end
    for _,b in frame:GetDescendants() do
        if not b:IsA('GuiButton') then continue end
        if target then
            local name = l.name:lower()
            if b.Name:lower()~=name and not (b:IsA('TextButton') and b.Text:lower()==name) then continue end
            if b~=target then return stop('Which button called '..quote(l.name)..' in '..quote(frame.Name)..' should I change?') end
        end
        total += 1
        if b~=donor then
            if not b:IsA('TextButton') then return stop(quote(b.Name)..' is a picture button. Should I leave it as it is?') end
            local before = #writes
            for _,p in props do change(b,p,donor[p]) end
            local own = b:FindFirstChildOfClass('UICorner')
            if table.find(l.what,'corners') then
                if own and not corner then return stop('Only some of these buttons have rounded corners. Should I match the colours and font alone?') end
                if corner and own then change(own,'CornerRadius',corner.CornerRadius)
                elseif corner then
                    bind(b)
                    table.insert(square,b)
                end
            end
            if #writes>before or square[#square]==b then n += 1 end
        end
    end
    if #square>0 then
        extra += #square
        table.insert(made,('%d new rounded corners'):format(#square))
        local radius = corner.CornerRadius
        table.insert(makes,function()
            for _,b in square do
                assert(not b:FindFirstChildOfClass('UICorner'))
                local c = Instance.new('UICorner')
                field(c,'CornerRadius',radius)
                field(c,'Parent',b)
            end
        end)
    end
    if target then
        if total~=1 then return stop('Which button called '..quote(l.name)..' in '..quote(frame.Name)..' should I change?') end
        say('Only %s in %s matches %s on %s. Texts, positions and all other buttons as before.',quote(l.name),quote(frame.Name),quote(donor.Name),table.concat(l.what,', '))
    else
        say('All %d buttons in %s match on %s: %d changed. Copied from %s, which stays as it was. Texts, positions and other menus as before.',total,quote(frame.Name),table.concat(l.what,', '),n,quote(donor.Name))
    end
end

function handlers.fit(l)
    local frame = pick(l.key)
    if not frame then return end
    if frame.Parent.ScreenInsets~=Enum.ScreenInsets.CoreUISafeInsets then return stop(frame.Name..' does not keep to the safe area of a phone. Should I switch that on first?') end
    local buttons, other = menuParts(frame)
    if #buttons<1 or #other>0 then return stop(frame.Name..' holds more than buttons. Which part of it should I fit?') end
    local before = {}
    for _,d in SCREENS do table.insert(before,cutOff(frame,d[2],d[3])) end
    local height = l.height or 48
    local tall = #buttons*(height+8)+16
    if tall>SCREENS[1][3]-8 then return stop(('%d buttons of %d pixels do not fit on a phone. How tall may they be?'):format(#buttons,height)) end
    bind(frame.Parent,frame.Parent.ScreenInsets)
    if l.panel then
        change(frame,'AnchorPoint',Vector2.new(.5,.5));change(frame,'Position',UDim2.new(.5,0,.5,0))
        change(frame,'Size',UDim2.new(.22,184,0,tall))
    end
    for i,b in buttons do
        if l.panel then
            change(b,'AnchorPoint',Vector2.new(0,0));change(b,'Position',UDim2.new(0,12,0,12+(i-1)*(height+8)))
            change(b,'Size',UDim2.new(1,-24,0,height))
        else
            local gap = 0
            local fw,fh = screen(frame.Size,SCREENS[1][2],SCREENS[1][3])
            local _,y = screen(b.Position,fw,fh)
            if buttons[i+1] then _,gap = screen(buttons[i+1].Position,fw,fh);gap -= y else gap = fh-y end
            if height>gap then return stop(('Buttons of %d pixels would overlap in %s. Should I also lay the menu out again?'):format(height,frame.Name)) end
            change(b,'Size',UDim2.new(b.Size.X.Scale,b.Size.X.Offset,0,height))
        end
    end
    if l.panel then
        say('%s was cut off by %d pixels on a phone. Now it is centred and all of it shows on phone, tablet and PC, its %d buttons %d pixels tall. Texts and other menus as before.',quote(frame.Name),before[1],#buttons,height)
    else
        say('The %d buttons in %s are %d pixels tall now.',#buttons,quote(frame.Name),height)
    end
end

function handlers.sign(l)
    local sign, spawn = pick(l.key), pick(l.spawn)
    if not sign or not spawn then return end
    local face = sign:FindFirstChildOfClass('SurfaceGui')
    local label = face and face:FindFirstChildOfClass('TextLabel')
    bind(sign,sign.CFrame,sign.Size);bind(spawn,spawn.CFrame);bind(face,face.Face);bind(label,label.Text)
    if l.letters then change(label,'TextColor3',Color3.fromHex(l.letters));say('The letters on %s are %s now.',quote(sign.Name),l.letters) end
    if l.backing then
        change(label,'BackgroundColor3',Color3.fromHex(l.backing));change(label,'BackgroundTransparency',0)
        say('The board behind them is %s now.',l.backing)
    end
    if not l.bigger then return end
    local eye = spawn.CFrame.Position+v(0,5,0)
    local distance = (sign.CFrame.Position-eye).Magnitude
    local old = sign.Size
    local most = if l.times then old.Y*l.times else math.max(old.Y*1.5,distance*.09)
    local least = if l.times then most else math.max(old.Y*1.3,distance*.084)
    -- An old sign may hang low already. What is newly covered must leave room for a head.
    local function headroom(width, bottom)
        for i=0,8 do
            local side = (i/8-.5)*width
            local p = sign.CFrame.Position+sign.CFrame.RightVector*side
            local hit = cast(v(p.X,bottom+.2,p.Z),5.45,{sign})
            if hit and math.abs(side)>old.X/2 then return false,hit.Position.Y+5.3 end
            if hit and bottom<sign.CFrame.Position.Y-old.Y/2-.001 then return false,sign.CFrame.Position.Y-old.Y/2 end
        end
        return true
    end
    local function visible(pose, size)
        for _,c in {{0,0},{-.45,0},{.45,0},{0,-.4},{0,.4}} do
            local at = (pose*CFrame.new(c[1]*size.X,c[2]*size.Y,0)).Position
            local hit = workspace:Raycast(eye,(at-eye)*.985)
            if hit and hit.Instance~=sign then return false end
        end
        return true
    end
    local h = most
    while h>=least-.001 do
        local wide = if l.times then old.X*l.times else math.max(old.X*h/old.Y*.62,old.X*1.3,h*.65*#label.Text)
        for _,width in if l.times then {wide} else {wide,math.max(old.X*1.2,h*.5*#label.Text)} do
            local size = v(width,h,old.Z)
            local bottom = sign.CFrame.Position.Y-old.Y/2
            for _,low in {sign.CFrame.Position.Y-h/2,bottom,bottom+.75,bottom+1.5,bottom+2.25,bottom+3} do
                if not l.stay or low==sign.CFrame.Position.Y-h/2 then
                    local pose = sign.CFrame+v(0,low+h/2-sign.CFrame.Position.Y,0)
                    if #within(pose,size,{sign})==0 and headroom(width,low) and visible(pose,size) then
                        change(sign,'Size',size)
                        change(sign,'CFrame',pose)
                        change(label,'TextScaled',true)
                        touched[sign] = true
                        say('%s grew from %.1f by %.1f to %.1f by %.1f studs and its letters with it, about %.1f times as tall%s. Nothing stands between it and the spawn %d studs away. Same words, same colours, same spot.',
                            quote(sign.Name),old.X,old.Y,width,h,h/old.Y,if low>bottom+.01 then (', raised by %.1f so nobody bumps into it'):format(low-bottom) else '',distance)
                        facts.sign = {letters=hex(label.TextColor3),backing=hex(label.BackgroundColor3)}
                        return
                    end
                end
            end
        end
        h -= math.max(.1,(most-least)/6)
    end
    stop('There is no room for a sign of that size there. Should I move it, or make it a little bigger only?')
end

function handlers.replace(l)
    local source = pick(l.new)
    if not source or not inspect(source) then return end
    local box, size = source:GetBoundingBox()
    local offset = box:ToObjectSpace(source:GetPivot())
    local w, d = foot(source)
    local all, places = {}, {}
    for _,key in l.keys do
        local old = pick(key)
        if not old then return end
        table.insert(all,old)
    end
    local name, total, singles = all[1].Name, 0, 0
    for _,o in workspace:GetDescendants() do
        if o.Name==name and (physical(o) or container(o)) then
            total += 1
            if physical(o) then singles += 1 end
        end
    end
    if not l.selected and total~=#all then
        return stop(('I found %d called %s, including %d single parts. I cannot replace all of them together. Which models should I take?'):format(total,quote(name),singles))
    end
    for _,old in all do
        if not old:IsA('Model') then
            return stop(('I found %d called %s. This is %s, not a model. I left them alone. Which model should I replace?'):format(total,quote(old.Name),if physical(old) then 'a single part' else 'a folder'))
        end
        if not inspect(old) then return end
    end
    for _,old in all do
        local original, extent = old:GetBoundingBox()
        local bottom = original.Position-v(0,extent.Y/2,0)
        local now = original+v(0,(size.Y-extent.Y)/2,0)
        local pose = now*offset
        local pivot = old:GetPivot()
        if (pose.Position-pivot.Position).Magnitude<.001 then pose = pivot end
        local hit = cast(bottom+v(0,1,0),2,all)
        if not hit or math.abs(hit.Position.Y-bottom.Y)>.06 or not level(now,w,d,hit.Position.Y,all) then
            return stop(('One of the %d does not stand on firm ground where it is. Should I leave that one out?'):format(#all))
        end
        if #within(now,size,all)>0 then return stop(('%s is bigger, and one of the %d would stick into its neighbour. Should I leave that one out?'):format(source.Name,#all)) end
        local before = pinches(solids(old),bottom.Y,all)
        for p in pinches(solids(source,source:GetPivot(),pose),bottom.Y,all) do
            if not before[p] then return stop(('%s is bigger, and one would close the way next to %s. Should I leave that one out?'):format(source.Name,p.Name)) end
        end
        for _,other in places do
            local gap = now.Position-other.at
            if math.abs(gap.Y)<size.Y and v(gap.X,0,gap.Z).Magnitude<math.max(size.X,size.Z) then return stop('Two of the new ones would grow into each other. Which should I leave out?') end
        end
        table.insert(places,{old=old,pose=pose,parent=old.Parent,at=now.Position})
        touched[old] = true
        breathe()
    end
    for _,p in places do table.insert(bound,tostring(p.pose)) end
    extra += 2*#places
    table.insert(made,('remove %d %s, add %d %s'):format(#places,quote(name),#places,quote(source.Name)))
    say('Replaced %d of %d called %s with %s of %s: same spots, same facing, on the ground and anchored. The model in storage is unchanged.%s',
        #places,total,quote(name),if #places==1 then 'one copy' else #places..' copies',quote(source.Name),
        if total>#places then (' %d others called %s stay as they are.'):format(total-#places,quote(name)) else '')
    table.insert(makes,function() for _,p in places do put(source,p.pose,p.parent,p.old) end end)
end

function handlers.row(l)
    local source, way = pick(l.model), pick(l.way)
    if not source or not way or not inspect(source) then return end
    local line = course(way)
    if not line then return stop('Which road or path should they stand along? Select it in Studio.') end
    for _,p in line.slabs do bind(p,p.Size,p.CFrame) end
    local box, size = source:GetBoundingBox()
    local offset = box:ToObjectSpace(source:GetPivot())
    local w, d = foot(source)
    if offset.UpVector.Y<.999 then return stop('Which upright lamp should I copy?') end
    local mine = {}
    for _,p in line.slabs do mine[p] = true end
    local function slot(side, s)
        local mid, flat = along(line,s)
        local out = v(-flat.Z,0,flat.X)*side
        local base = mid+out*(line.width/2+4.25+size.Z/2)
        local hit = cast(base+v(0,3,0),7,{})
        if hit and hit.Position.Y-mid.Y>1.5 then return end
        if not hit or not hit.Instance.Anchored or mine[hit.Instance] or mid.Y-hit.Position.Y>3.6 then return nil,'no ground' end
        local o = hit.Instance
        if o~=workspace and not o:IsA('Terrain') then
            if o:IsA('SpawnLocation') then return end
            if kindOfWay(o,DRIVE) then return nil,'crossing' end
            if kindOfWay(o) then
                local q = o.CFrame:PointToObjectSpace(hit.Position)
                local narrow = if o.Size.X<o.Size.Z then 'X' else 'Z'
                if o.Size[narrow]/2+math.abs(q[narrow])-size.Z/2<4 then return end
            end
        end
        local pose = CFrame.lookAt(hit.Position,hit.Position-out)
        if not level(pose,w,d,hit.Position.Y,{}) then return end
        local full = pose+v(0,size.Y/2,0)
        if #within(full,size+v(.5,-.1,.5),{o})>0 then return end
        -- Leave a person's width to everything that stands around, and all of the space in front of doors and signs.
        for _,p in within(pose+v(0,2.8,0),v(size.X+7.2,5,size.Z+7.2),{o}) do
            if not mine[p] and p.CFrame.Position.Y+p.Size.Y/2>hit.Position.Y+1.2 then return end
        end
        local a, b = pose.RightVector, pose.LookVector
        local street
        for _,x in {-1,1} do
            local p = hit.Position+a*(x*(size.X/2+1.5))
            local under = cast(p+v(0,3,0),7,{})
            if under and under.Instance~=workspace and not under.Instance:IsA('Terrain') and not mine[under.Instance] and kindOfWay(under.Instance,DRIVE) then street = true end
        end
        if street then return nil,'crossing' end
        return full
    end
    local margin = 5
    local free, reason, slots = {}, {}, math.floor((line.length-2*margin)*2)
    for _,side in {1,-1} do
        free[side],reason[side] = {},{}
        for i=0,slots do
            local got, why = slot(side,margin+i/2)
            free[side][i] = got or false;reason[side][i] = why
            breathe()
        end
    end
    local least = math.ceil((size.X+4)*2)
    local best
    -- One pitch for the whole row, a stud more or less where something stands. Only a bridge or a crossing may leave a step
    -- empty, and between two empty steps stand at least two: otherwise nobody would call it even.
    local function near(side, i)
        for _,d in {0,1,-1,2,-2} do if i+d>=0 and i+d<=slots and free[side][i+d] then return i+d,math.abs(d) end end
    end
    local function line_(side, first, pitch)
        local spots, score, holes, stand, before, why = {}, 0, 0, 0, false, {}
        for i=first,slots,pitch do
            local at, off = near(side,i)
            if at then
                if stand==0 and before and #spots>0 then holes += 1 end
                table.insert(spots,at);stand += 1;score += off/2
            else
                local kind = reason[side][i]
                if not kind then return end
                if stand==1 and before then return end
                why[kind] = true;score += 1
                before = before or #spots>0;stand = 0
            end
        end
        local last = first+(slots-first)//pitch*pitch
        return {spots=spots,score=score+holes*2+math.abs(first-(slots-last))/pitch,why=why}
    end
    local function try(sides, floor)
        local few = if #sides==2 then math.max(1,l.count//2-2) else math.max(1,l.count-1)
        for pitch=math.min(slots,slots//few+2),floor,-1 do
            local row = {}
            for k,side in sides do
                row[k] = {}
                for first=0,math.min(pitch-1,slots) do row[k][first] = line_(side,first,pitch) end
            end
            local function take(score, picks)
                if best and score>=best.score then return end
                local list, why, low, high = {}, {}, 1e9, 0
                for k,pick_ in picks do
                    for n,i in pick_.spots do
                        table.insert(list,{free[sides[k]][i],sides[k]})
                        local gap = n>1 and i-pick_.spots[n-1]
                        if gap and gap<pitch*1.5 then low = math.min(low,gap/2);high = math.max(high,gap/2) end
                    end
                    for kind in pick_.why do why[kind] = true end
                end
                best = {score=score,list=list,low=low,high=high,why=why,sides=#sides}
            end
            for first,a in row[1] do
                if #sides==1 then
                    if #a.spots==l.count then take(a.score,{a}) end
                else
                    for other,b in row[2] do
                        if #a.spots+#b.spots==l.count and math.abs(#a.spots-#b.spots)<=(if l.sides=='both' then 0 else 1) then
                            local shift = math.abs(first-other)
                            take(2+a.score+b.score+(if shift==0 or math.abs(shift*2-pitch)<=1 then 0 else 1),{a,b})
                        end
                    end
                end
            end
            breathe()
        end
    end
    local function search()
        if l.sides=='one' then try({1},least);try({-1},least)
        elseif l.sides=='both' then try({1,-1},least)
        else
            try({1},math.max(least,18));try({-1},math.max(least,18))
            try({1,-1},least)
            if not best then try({1},least);try({-1},least) end
        end
    end
    search()
    if not best then
        local wanted = l.count
        while not best and l.count>1 do l.count -= if l.sides=='both' then 2 else 1;search() end
        return stop(if best then ('%d do not fit along %s with equal gaps and room to walk, %d do. Shall I take %d?'):format(wanted,way.Name,l.count,l.count)
            else ('There is no clear ground beside %s for them. Which stretch should I take?'):format(way.Name))
    end
    local low, high = 1e9, -1e9
    for _,p in best.list do
        table.insert(spots,p[1].Position)
        table.insert(bound,tostring(p[1]))
        low = math.min(low,p[1].Position.Y);high = math.max(high,p[1].Position.Y)
    end
    local left = {}
    if best.why['no ground'] then table.insert(left,'where the road has no ground beside it, such as on a bridge') end
    if best.why.crossing then table.insert(left,'where another road crosses') end
    extra += #best.list
    table.insert(made,('%d copies of %s in a new folder %s'):format(#best.list,quote(source.Name),quote(source.Name..'s')))
    say('%d copies of %s stand along %s on %s, spaced evenly, one every %s studs from one end to the other, %d studs off its edge, facing it, each on the ground and anchored.%s None stands in the road, in a crossing or in front of a door or sign. %s in storage is unchanged.',
        #best.list,quote(source.Name),quote(way.Name),if best.sides==2 then 'both sides' else 'one side',if best.high-best.low<.1 then ('%.1f'):format(best.high) else ('%.1f to %.1f'):format(best.low,best.high),4,
        if #left>0 then ' A step is left empty '..table.concat(left,' and ')..'.' else '',quote(source.Name))
    table.insert(makes,function()
        local folder = Instance.new('Folder');folder.Name = source.Name..'s'
        for _,p in best.list do put(source,p[1]*offset,folder) end
        field(folder,'Parent',workspace)
    end)
end

function handlers.trail(l)
    local from, to = pick(l.from), pick(l.to)
    if not from or not to then return end
    bind(from,from.CFrame);bind(to,(bounds(to)))
    local way = l.along and pick(l.along)
    local path = walk(from,to,way,false)
    local jumping = not path
    path = path or walk(from,to,way,true)
    if not path then return stop(('I found no way on foot from %s to %s. Which way do the players take?'):format(from.Name,to.Name)) end
    -- Soften the grid, then set an arrow about every nine studs of the way.
    local points, far = {}, {0}
    for i,n in path do
        local sum, count = v(0,0,0), 0
        for k=math.max(1,i-3),math.min(#path,i+3) do sum += path[k].at;count += 1 end
        local p = sum/count
        table.insert(points,v(p.X,n.at.Y,p.Z))
        if i>1 then far[i] = far[i-1]+(points[i]-points[i-1]).Magnitude end
    end
    local length = far[#far]
    local function at(s)
        for i=2,#points do
            if far[i]>=s or i==#points then
                local a,b = points[i-1],points[i]
                return a+(b-a)*math.clamp((s-far[i-1])/math.max(far[i]-far[i-1],.001),0,1),i
            end
        end
    end
    local poses, last, widest, wheels = {}, -1, 0, {}
    local function lay(s)
        local p, i = at(s)
        local ahead = at(math.min(length,s+4))
        local behind = at(math.max(0,s-4))
        local flat = v(ahead.X-behind.X,0,ahead.Z-behind.Z)
        if flat.Magnitude<1 then return end
        for _,base in {p,path[i].at} do
            local hit = cast(v(base.X,path[i].at.Y+2.5,base.Z),5,{from,to})
            if hit and not hit.Instance.Anchored then wheels[hit.Instance] = true end
            if hit and hit.Instance.Anchored then
                local pose = CFrame.lookAt(hit.Position+v(0,.06,0),hit.Position+v(0,.06,0)+flat)
                if level(pose,3.4,2.6,hit.Position.Y,{from,to}) and #within(pose+v(0,2.6,0),v(3.4,5,2.6),{from,to})==0
                    and #within(pose,v(4,.1,4),{hit.Instance})==0 then return pose end
            end
        end
    end
    local gap = length/math.max(1,math.floor(length/9))
    for s=gap*.6,length-1,gap do
        for _,off in {0,1,-1,2,-2,3,-3,4,-4} do
            local t = s+off
            if t>1 and t<length and t-last>=4.5 then
                local pose = lay(t)
                if pose then
                    if last>=0 then widest = math.max(widest,t-last) end
                    table.insert(poses,pose);last = t
                    break
                end
            end
        end
        breathe()
    end
    if #poses<2 or widest>46 or length-last>40 then return stop(('Too little firm ground for arrows between %s and %s. Which way should they follow?'):format(from.Name,to.Name)) end
    for _,p in poses do table.insert(bound,tostring(p));table.insert(spots,p.Position) end
    local moving, hops, over = 0, 0, {}
    for _ in wheels do moving += 1 end
    for _,n in path do
        if n.jump then hops += 1 end
        local o = n.hit.Instance
        if o~=workspace and not o:IsA('Terrain') and WAY[clean(o.Parent.Name)] then over[o.Parent.Name] = true end
    end
    -- Side roads: at each of them an arrow has to lie.
    local crossings, bare, lastCross = 0, 0, -99
    for i,n in path do
        local a,b = points[math.max(1,i-2)],points[math.min(#points,i+2)]
        local flat = v(b.X-a.X,0,b.Z-a.Z)
        if far[i]-lastCross>14 and flat.Magnitude>1 and physical(n.hit.Instance) then
            local out = v(-flat.Unit.Z,0,flat.Unit.X)
            for _,side in {-1,1} do
                local hit = cast(n.at+out*side*(math.min(n.hit.Instance.Size.X,n.hit.Instance.Size.Z)/2+10)+v(0,2,0),4,{from,to})
                local o = hit and hit.Instance
                if o and o~=workspace and not o:IsA('Terrain') and o~=n.hit.Instance and kindOfWay(o,DRIVE) and not (way and o:IsDescendantOf(way))
                    and o.Parent==n.hit.Instance.Parent and far[i]-lastCross>14 then
                    crossings += 1;lastCross = far[i]
                    local near = 99
                    for _,p in poses do near = math.min(near,v(p.Position.X-n.at.X,0,p.Position.Z-n.at.Z).Magnitude) end
                    if near>12 then bare += 1 end
                end
            end
        end
    end
    local names = {}
    for name in over do table.insert(names,quote(name)) end
    table.sort(names)
    extra += #poses
    table.insert(made,('%d arrows in a new folder %s'):format(#poses,quote('Arrows to '..to.Name)))
    say('%d arrows lie on the ground from %s to %s, one about every %d studs along a way of %d studs%s that I checked step by step%s%s%s%s. Each points along the way. They are bright yellow, 3 studs wide, anchored, and nobody trips over them.',
        #poses,quote(from.Name),quote(to.Name),math.floor(length/#poses+.5),length,
        if hops==0 and path[#path].at.Y-path[1].at.Y>4 then (', %d up by steps or stairs'):format(path[#path].at.Y-path[1].at.Y+.5) else '',
        if #names>0 then ' over '..table.concat(names,' and ') else '',
        if crossings>0 then (if bare>0 then (', past %d crossings, %d of them without an arrow'):format(crossings,bare) else (', with an arrow at each of the %d crossings'):format(crossings)) else '',
        if hops>0 then (', with %d jumps'):format(hops) else '',
        if moving>0 then (', none on the %d moving platforms'):format(moving) else '')
    table.insert(makes,function()
        local folder = Instance.new('Folder');folder.Name = 'Arrows to '..to.Name
        for _,pose in poses do
            for _,side in {-1,1} do
                local part = Instance.new('Part')
                part.Name = 'Arrow';part.Size = v(.4,.12,2.15);part.Color = Color3.fromRGB(255,204,55);part.Material = Enum.Material.Neon
                part.CFrame = pose*CFrame.new(side*.92,0,0)*CFrame.Angles(0,side*math.pi/4,0)
                part.Anchored = true;part.CanCollide = false;part.CanTouch = false;part.CanQuery = false
                field(part,'Parent',folder)
                touched[part] = true
            end
        end
        field(folder,'Parent',workspace)
    end)
end

-- ---- a drawing's worth of boxes around what changes ---------------------------------
local function picture()
    local low, high
    for o in touched do
        if o.Parent then
            local box,size = bounds(o)
            local r = v(size.Magnitude/2,size.Magnitude/2,size.Magnitude/2)
            low = if low then low:Min(box.Position-r) else box.Position-r
            high = if high then high:Max(box.Position+r) else box.Position+r
        end
    end
    for _,p in spots do low = if low then low:Min(p) else p;high = if high then high:Max(p) else p end
    if not low then return end
    low -= v(14,8,14);high += v(14,8,14)
    local boxes = {}
    for _,p in workspace:GetDescendants() do
        if physical(p) and p.Transparency<.95 and #boxes<2500 then
            local c = p.CFrame.Position
            local r = math.max(p.Size.X,p.Size.Z)/2
            if c.X+r>low.X and c.X-r<high.X and c.Z+r>low.Z and c.Z-r<high.Z and c.Y+p.Size.Y/2>low.Y and c.Y-p.Size.Y/2<high.Y then
                local new = touched[p] or false
                for o in touched do if new then break end;new = p:IsDescendantOf(o) end
                local face = p:FindFirstChildOfClass('SurfaceGui')
                local label = face and face:FindFirstChildOfClass('TextLabel')
                table.insert(boxes,{round(c.X),round(c.Y*10)/10,round(c.Z),p.Size.X,p.Size.Y,p.Size.Z,p.CFrame.LookVector.X,p.CFrame.LookVector.Z,p.Color:ToHex(),new,
                    label and {label.Text,label.TextColor3:ToHex(),label.BackgroundColor3:ToHex(),label.TextScaled} or nil})
            end
        end
        breathe()
    end
    return {boxes=boxes,view={low.X,low.Y,low.Z,high.X,high.Y,high.Z}}
end
local function screens()
    local list = {}
    for _,l in q.lines do
        local f = (l['do']=='fit' or l['do']=='look') and objects[l.key]
        if f then
            local buttons = menuParts(f)
            local menu = {}
            for i,d in SCREENS do
                local fw,fh = screen(f.Size,d[2],d[3])
                local x,y = screen(f.Position,d[2],d[3])
                x -= fw*f.AnchorPoint.X;y -= fh*f.AnchorPoint.Y
                local rows = {}
                for _,b in buttons do
                    local w,h = screen(b.Size,fw,fh)
                    local bx,by = screen(b.Position,fw,fh)
                    local corner = b:FindFirstChildOfClass('UICorner')
                    local text = b:IsA('TextButton')
                    table.insert(rows,{round(x+bx-w*b.AnchorPoint.X),round(y+by-h*b.AnchorPoint.Y),round(w),round(h),if text then b.Text else '',b.BackgroundColor3:ToHex(),if text then b.TextColor3:ToHex() else '000000',corner and corner.CornerRadius.Offset or 0})
                end
                menu[i] = {round(x),round(y),round(fw),round(fh),rows}
            end
            table.insert(list,menu)
        end
    end
    return if #list>0 then list else nil
end

for _,l in q.lines do
    handlers[l['do']](l)
    if problem then return if problem=='moved' then 'TP:moved' else 'TP:ask:'..problem end
end
if #makes==0 and #writes==0 then return 'TP:same' end
if #writes+extra>10000 then return 'TP:ask:That is more than 10,000 changes at once. Which smaller group should I start with?' end
for o in checked do
    if not safe(o) then return 'TP:ask:'..(o.Name:gsub('[%c?]',' '):sub(1,60))..' is locked or part of a package. Which other one should I use?' end
    breathe()
end
local bytes = game:GetService('EncodingService'):ComputeStringHash(table.concat(bound,'\1')..table.concat(notes,'\1'),Enum.HashAlgorithm.Sha256)
local digest = bytes:gsub('.',function(c) return ('%02x'):format(string.byte(c)) end)
if not q.expected then
    -- Counted from the writes themselves, so that the card cannot leave one out.
    local per, order = {}, {}
    for _,row in writes do
        local kind = if row[2]=='Parent' then 'removed' else row[2]
        if not per[kind] then per[kind] = 0;table.insert(order,kind) end
        per[kind] += 1
    end
    table.sort(order)
    for _,kind in order do table.insert(made,(if kind=='removed' then '%d removed' else kind..' of %d'):format(per[kind])) end
    return reply({fields=table.concat(made,', '),bound=digest,notes=notes,facts=facts,changes=#writes+extra,world=picture(),screens=screens()})
end
if q.expected~=digest then return 'TP:moved' end
for o,id in checked do
    if identity(o)~=id then return 'TP:moved' end
    breathe()
end
for _,row in writes do if row[1][row[2]]~=row[3] then return 'TP:moved' end end
if running:IsRunning() then return 'TP:playing' end
if not localEdit() then return 'TP:local' end
if not sameSelection(game:GetService('Selection'):Get()) then return 'TP:moved' end
local history = game:GetService('ChangeHistoryService')
local recording = history:TryBeginRecording(q.mark)
if not recording then return 'TP:busy' end
local playing = false
local ok = pcall(function()
    -- One history step, even for a whole city. After giving Studio a frame, check
    -- the completed portion against the new values, and the rest against the old.
    local removed = {}
    if #writes>400 then
        for _,w in writes do
            if w[2]=='Anchored' then w[5] = w[1].CFrame end
        end
    end
    for i,row in writes do
        if i>1 and (i-1)%400==0 then
            task.wait()
            playing = running:IsRunning()
            assert(not playing and localEdit() and sameSelection(game:GetService('Selection'):Get()))
            for o,id in checked do assert(removed[o] or identity(o)==id) end
            for root,count in anchorGroups do assert(#root:GetDescendants()==count) end
            for j,w in writes do
                assert(matches(w[1][w[2]],if j<i then w[4] else w[3]))
                if w[5] then assert(not w[1].Locked and w[1].CFrame==w[5]) end
            end
        end
        assert(row[1][row[2]]==row[3] and identity(row[1])==checked[row[1]])
        field(row[1],row[2],row[4])
        if row[2]=='Parent' and row[4]==nil then removed[row[1]] = true end
    end
    for _,make in makes do make() end
    for _,row in writes do assert(matches(row[1][row[2]],row[4])) end
end)
history:FinishRecording(recording,if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel)
if not ok then return if playing then 'TP:interrupted' else 'TP:failed' end
local available, mark = history:GetCanUndo()
if not available or mark~=q.mark then return 'TP:history' end
return reply({done=true,world=picture(),screens=screens()})
