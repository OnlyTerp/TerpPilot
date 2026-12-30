-- Uses the real save module, a deterministic clock and an isolated in-memory UpdateAsync contract.
local now, failures, calls, budget, records, waits = 100, 0, 0, 1, {}, {}
local before
local store = {}
function store:UpdateAsync(key, transform)
    calls += 1
    if failures > 0 then failures -= 1 error('unavailable') end
    if before then local f = before before = nil f() end
    local nextRow = transform(records[key])
    if nextRow then records[key] = nextRow end
    return nextRow
end
local function pool(name)
    return Progress.new(store, name, function() return now end, function(n) table.insert(waits,n) now += n end, function() return budget end)
end
local a, b = pool('a'), pool('b')
failures = 4
local failed = a.open(1)
assert(not failed.enabled and calls == 4 and table.concat(waits, ',') == '1,2,4')
failed.data.Coins = 500
a.flush(failed, true)
assert(calls == 4 and not records['player:1'])
budget = 0
assert(not a.open(2).enabled and calls == 4)
budget = 1
records['player:3'] = {schema = 1, Coins = 29, Level = 1}
failures = 1
local old = a.open(3)
assert(old.enabled and old.data.Coins == 29 and old.data.Wins == 0 and old.data.Level == 1)
local locked = b.open(3)
assert(not locked.enabled)
locked.data.Coins = 200
b.flush(locked,true)
assert(records['player:3'].data.Coins == 29)
old.data.Coins = 35
before = function()
    old.data.Coins = 42
    a.flush(old,true)
end
a.flush(old,false)
local saved = records['player:3']
assert(saved.version == 3 and not saved.owner and saved.data.Coins == 42)
local again = b.open(3)
assert(again.enabled and again.data.Coins == 42)
now += 121
local newer = a.open(3)
assert(newer.enabled)
again.data.Coins = 0
b.flush(again,true)
assert(again.failed and records['player:3'].data.Coins == 42)
newer.data.Coins = {}
a.flush(newer,true)
assert(newer.failed and records['player:3'].data.Coins == 42)
records['player:4'] = {schema = 9, Coins = 42}
assert(not a.open(4).enabled and records['player:4'].schema == 9)
print('load failure, budget, migration, contention, leave mid-save, rejoin, expiry and invalid data: OK')
