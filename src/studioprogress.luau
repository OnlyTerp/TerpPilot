-- Fixed server ModuleScript. Never part of a model prompt. Studio and the rehearsal use memory only.
local Progress = {}
local defaults = {Coins = 0, Stock = 0, Goods = 0, Access = 0, Level = 0, Stage = 0, Wins = 0, Best = 0, Collected = 0, Elapsed = 0}
local function fields(old)
    local row = table.clone(defaults)
    for name in defaults do
        local n = old[name]
        if n ~= nil then
            if type(n) ~= 'number' or n < 0 or n > 2147483647 or n % 1 ~= 0 then return nil end
            row[name] = n
        end
    end
    return row
end

-- The store is an UpdateAsync interface, never a model-selected name, key or function.
function Progress.new(store, server, clock, sleep, budget)
    local serial = 0
    local function write(file, opening, final)
        local snapshot = fields(file.data)
        if not snapshot then return false end
        local function change(old)
            if old == nil then old = {} end
            if type(old) ~= 'table' or (old.schema or 1) > 2 then return nil end
            if old.data ~= nil and type(old.data) ~= 'table' then return nil end
            local now = clock()
            local revision = old.version or 0
            if opening then
                if old.owner and old.owner ~= file.owner and old.expires > now then return nil end
            elseif old.owner ~= file.owner or old.expires <= now or revision ~= file.version then
                return nil
            end
            local data = if opening then fields(old.data or old) else snapshot
            if not data then return nil end
            return {schema = 2, version = revision + 1, data = data,
                owner = if final then nil else file.owner, expires = if final then 0 else now + 120}, {file.id}
        end
        for attempt = 1, 4 do
            if attempt > 1 then sleep(2 ^ (attempt - 2)) end
            if budget() > 0 then
                local ok, result = pcall(store.UpdateAsync, store, file.key, change)
                if ok then
                    if not result then return false end -- cancelled: locked, stale, corrupt or newer schema
                    file.version = result.version
                    if opening then file.data = table.clone(result.data) end
                    return true
                end
            end
        end
        return false
    end
    local pool = {}
    function pool.open(id)
        serial += 1
        local file = {id = id, key = 'player:' .. id, owner = server .. ':' .. serial, data = table.clone(defaults)}
        file.enabled = write(file, true, false)
        return file
    end
    function pool.flush(file, leaving)
        if leaving then file.closing = true end
        if file.saving or not file.enabled then return end
        file.saving = true
        repeat
            local final = file.closing
            local saved = write(file, false, final)
            if not saved then file.failed = true end
            if final or not saved then file.enabled = false end
            -- Leaving during an autosave queues a second snapshot, not a competing write.
        until not file.closing or not file.enabled
        file.saving = false
    end
    return pool
end

local active, listeners = {}, {}
function Progress.publish(p)
    local file = active[p]
    if not file or not file.data then return end
    for name, value in file.data do p:SetAttribute(name, value) end
    p:SetAttribute('Unsaved', not file.enabled)
    p:SetAttribute('Ready', true)
end
function Progress.get(p)
    local file = active[p]
    return if file and not file.closing then file.data else nil
end
function Progress.each(fn)
    table.insert(listeners, fn)
    for p in active do if Progress.get(p) then fn(p) end end
end
function Progress.character(fn)
    Progress.each(function(p)
        p.CharacterAdded:Connect(function(c) fn(p,c) end)
        if p.Character then fn(p,p.Character) end
    end)
end
local started = false
function Progress.start()
    if started then return end
    started = true
    local players = game:GetService('Players')
    local pool
    if game:GetService('RunService'):IsStudio() then
        local memory = {}
        local function update(_, k, transform)
            local value = transform(memory[k])
            if value then memory[k] = value end
            return value
        end
        pool = Progress.new({UpdateAsync = update}, 'studio', os.time, task.wait, function() return 1 end)
    else
        local service = game:GetService('DataStoreService')
        local key = script:GetAttribute('Namespace')
        pool = Progress.new(service:GetDataStore('TerpPilotGame_' .. key), game.JobId, os.time, task.wait, function()
            return math.min(service:GetRequestBudgetForRequestType(Enum.DataStoreRequestType.StandardRead),
                service:GetRequestBudgetForRequestType(Enum.DataStoreRequestType.StandardWrite))
        end)
    end
    local closing = false
    local function finish(p, file)
        pool.flush(file, true)
        while file.saving do task.wait(.1) end
        if file.failed then warn('Progress could not be saved') end
        active[p] = nil
    end
    local function join(p)
        if closing or active[p] then return end
        active[p] = {} -- retain the outstanding load through shutdown
        local file = pool.open(p.UserId)
        active[p] = file
        if closing or p.Parent ~= players then finish(p, file) return end
        p:SetAttribute('Step',0)
        Progress.publish(p)
        -- Server-side edits (including rehearsal setup) share the same schema. Client edits do not replicate.
        for name in defaults do
            p:GetAttributeChangedSignal(name):Connect(function() file.data[name] = p:GetAttribute(name) end)
        end
        for _, fn in listeners do fn(p) end
    end
    players.PlayerAdded:Connect(join)
    players.PlayerRemoving:Connect(function(p)
        local file = active[p]
        if file and file.data then finish(p, file) end
    end)
    for _, p in players:GetPlayers() do task.spawn(join, p) end
    game:BindToClose(function()
        closing = true
        for p, file in active do if file.data and not file.closing then task.spawn(finish, p, file) end end
        while next(active) do task.wait(.1) end
    end)
    task.spawn(function()
        while not closing do
            task.wait(45)
            for p, file in active do
                if file.enabled and not file.closing then
                    task.spawn(function()
                        pool.flush(file, false)
                        if file.failed then Progress.publish(p) end
                    end)
                end
            end
        end
    end)
end
return Progress
