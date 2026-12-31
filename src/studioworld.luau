-- A stand-in for Roblox that runs in the Luau command line: the rehearsal for a build, before anything reaches his place.
-- It checks every name and type against API (studioapi.json) and moves time by itself. It is no copy of the engine:
-- bodies are boxes, constraints are few, and one player is on a real client. What it can't do it says, instead of passing.
-- The line in front of this file defines API and q. The end of this file runs q.
local STEP = 1 / 60
local now, frame, running = 0, 0, false
local errors, prints, order = {}, {}, {}
local ctx = {side = 'server', name = 'build'}
local SERVER = ctx
local raise, luaType, luaTypeof = error, type, typeof
local kinds = {}
local env, X = {}, {}                          -- what a script can reach, and the parts of this file that need no name of their own

local function typeOf(x)
    if luaType(x) == 'table' then return kinds[getmetatable(x)] or 'table' end
    return luaTypeof(x)
end
function X.rawType(x)
    local t = typeOf(x)
    if t == 'Vector3' then return 'vector' end
    return if luaType(x) == 'table' and t ~= 'table' then 'userdata' else luaType(x)
end
local function fail(text, level) raise(text, (level or 1) + 1) end
local function kind(name, meta)
    kinds[meta] = name
    meta.__newindex = function(_, key) fail(key .. ' cannot be assigned to', 2) end
    return meta
end
local function num(x, at, call)
    if luaType(x) ~= 'number' then fail(`invalid argument #{at} to '{call}' (number expected, got {if x == nil then 'nil' else typeOf(x)})`, 3) end
    return x
end

---------------------------------------------------------------------------------------------- values
local V3, CF, C3 = {}, {}, {}
local v3, cf
local V3M = kind('Vector3', {})
function v3(x, y, z) return setmetatable({X = x, Y = y, Z = z}, V3M) end
local function isV(x) return luaType(x) == 'table' and getmetatable(x) == V3M end
local function needV(x, at, call)
    if not isV(x) then fail(`invalid argument #{at} to '{call}' (Vector3 expected, got {typeOf(x)})`, 3) end
    return x
end
X.vectorCalls = {
    Dot = function(a, b) needV(b, 1, 'Dot') return a.X * b.X + a.Y * b.Y + a.Z * b.Z end,
    Cross = function(a, b) needV(b, 1, 'Cross') return v3(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X) end,
    Lerp = function(a, b, t) needV(b, 1, 'Lerp') return v3(a.X + (b.X - a.X) * t, a.Y + (b.Y - a.Y) * t, a.Z + (b.Z - a.Z) * t) end,
    FuzzyEq = function(a, b, e) return (a - b).Magnitude <= (e or 1e-5) * (1 + a.Magnitude) end,
    Abs = function(a) return v3(math.abs(a.X), math.abs(a.Y), math.abs(a.Z)) end,
    Floor = function(a) return v3(math.floor(a.X), math.floor(a.Y), math.floor(a.Z)) end,
    Ceil = function(a) return v3(math.ceil(a.X), math.ceil(a.Y), math.ceil(a.Z)) end,
    Sign = function(a) return v3(math.sign(a.X), math.sign(a.Y), math.sign(a.Z)) end,
    Max = function(a, b) return v3(math.max(a.X, b.X), math.max(a.Y, b.Y), math.max(a.Z, b.Z)) end,
    Min = function(a, b) return v3(math.min(a.X, b.X), math.min(a.Y, b.Y), math.min(a.Z, b.Z)) end,
    Angle = function(a, b) return math.acos(math.clamp(a.Unit:Dot(b.Unit), -1, 1)) end,
}
V3M.__index = function(a, k)
    if k == 'Magnitude' or k == 'magnitude' then return math.sqrt(a.X * a.X + a.Y * a.Y + a.Z * a.Z) end
    if k == 'Unit' or k == 'unit' then
        local m = math.sqrt(a.X * a.X + a.Y * a.Y + a.Z * a.Z)
        return v3(a.X / m, a.Y / m, a.Z / m)
    end
    if k == 'x' then return a.X elseif k == 'y' then return a.Y elseif k == 'z' then return a.Z end
    return X.vectorCalls[k] or fail(`{tostring(k)} is not a valid member of Vector3`, 2)
end
local function pairUp(a, b, sign)
    if not isV(a) or not isV(b) then fail(`attempt to perform arithmetic ({sign}) on {typeOf(a)} and {typeOf(b)}`, 3) end
end
V3M.__add = function(a, b) pairUp(a, b, 'add') return v3(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
V3M.__sub = function(a, b) pairUp(a, b, 'sub') return v3(a.X - b.X, a.Y - b.Y, a.Z - b.Z) end
V3M.__unm = function(a) return v3(-a.X, -a.Y, -a.Z) end
V3M.__eq = function(a, b) return a.X == b.X and a.Y == b.Y and a.Z == b.Z end
V3M.__mul = function(a, b)
    if luaType(a) == 'number' then a, b = b, a end
    if luaType(b) == 'number' then return v3(a.X * b, a.Y * b, a.Z * b) end
    pairUp(a, b, 'mul')
    return v3(a.X * b.X, a.Y * b.Y, a.Z * b.Z)
end
V3M.__div = function(a, b)
    if luaType(b) == 'number' then return v3(a.X / b, a.Y / b, a.Z / b) end
    if luaType(a) == 'number' then return v3(a / b.X, a / b.Y, a / b.Z) end
    pairUp(a, b, 'div')
    return v3(a.X / b.X, a.Y / b.Y, a.Z / b.Z)
end
V3M.__tostring = function(a) return `{a.X}, {a.Y}, {a.Z}` end
V3.new = function(x, y, z) return v3(num(x or 0, 1, 'new'), num(y or 0, 2, 'new'), num(z or 0, 3, 'new')) end
V3.zero, V3.one, V3.xAxis, V3.yAxis, V3.zAxis = v3(0, 0, 0), v3(1, 1, 1), v3(1, 0, 0), v3(0, 1, 0), v3(0, 0, 1)
V3.FromNormalId = function(id)
    return ({Top = v3(0, 1, 0), Bottom = v3(0, -1, 0), Front = v3(0, 0, -1), Back = v3(0, 0, 1), Left = v3(-1, 0, 0), Right = v3(1, 0, 0)})[id.Name]
end

local V2M = kind('Vector2', {})
local function v2(x, y) return setmetatable({X = x, Y = y}, V2M) end
V2M.__index = function(a, k)
    if k == 'Magnitude' then return math.sqrt(a.X * a.X + a.Y * a.Y) end
    if k == 'Unit' then local m = math.sqrt(a.X * a.X + a.Y * a.Y) return v2(a.X / m, a.Y / m) end
    if k == 'Lerp' then return function(s, b, t) return v2(s.X + (b.X - s.X) * t, s.Y + (b.Y - s.Y) * t) end end
    if k == 'Dot' then return function(s, b) return s.X * b.X + s.Y * b.Y end end
    return fail(`{tostring(k)} is not a valid member of Vector2`, 2)
end
V2M.__add = function(a, b) return v2(a.X + b.X, a.Y + b.Y) end
V2M.__sub = function(a, b) return v2(a.X - b.X, a.Y - b.Y) end
V2M.__unm = function(a) return v2(-a.X, -a.Y) end
V2M.__eq = function(a, b) return a.X == b.X and a.Y == b.Y end
V2M.__mul = function(a, b)
    if luaType(a) == 'number' then a, b = b, a end
    return if luaType(b) == 'number' then v2(a.X * b, a.Y * b) else v2(a.X * b.X, a.Y * b.Y)
end
V2M.__div = function(a, b) return if luaType(b) == 'number' then v2(a.X / b, a.Y / b) else v2(a.X / b.X, a.Y / b.Y) end
V2M.__tostring = function(a) return `{a.X}, {a.Y}` end
env.Vector2 = {new = function(x, y) return v2(num(x or 0, 1, 'new'), num(y or 0, 2, 'new')) end, zero = v2(0, 0), one = v2(1, 1), xAxis = v2(1, 0), yAxis = v2(0, 1)}

-- x y z, then the rotation row by row
local CFM = kind('CFrame', {})
function cf(...) return setmetatable({...}, CFM) end
local function rotate(c, v) return v3(c[4] * v.X + c[5] * v.Y + c[6] * v.Z, c[7] * v.X + c[8] * v.Y + c[9] * v.Z, c[10] * v.X + c[11] * v.Y + c[12] * v.Z) end
local function unrotate(c, v) return v3(c[4] * v.X + c[7] * v.Y + c[10] * v.Z, c[5] * v.X + c[8] * v.Y + c[11] * v.Z, c[6] * v.X + c[9] * v.Y + c[12] * v.Z) end
local function toLocal(c, v) return unrotate(c, v3(v.X - c[1], v.Y - c[2], v.Z - c[3])) end
local function toWorld(c, v) local r = rotate(c, v) return v3(r.X + c[1], r.Y + c[2], r.Z + c[3]) end
local function product(a, b)
    local p = toWorld(a, v3(b[1], b[2], b[3]))
    local r = {p.X, p.Y, p.Z}
    for i = 0, 2 do
        for j = 0, 2 do
            r[4 + i * 3 + j] = a[4 + i * 3] * b[4 + j] + a[5 + i * 3] * b[7 + j] + a[6 + i * 3] * b[10 + j]
        end
    end
    return setmetatable(r, CFM)
end
local function inverse(c)
    local p = unrotate(c, v3(-c[1], -c[2], -c[3]))
    return cf(p.X, p.Y, p.Z, c[4], c[7], c[10], c[5], c[8], c[11], c[6], c[9], c[12])
end
local function axisAngle(axis, a)
    local u = if axis.Magnitude > 0 then axis.Unit else v3(0, 1, 0)
    local c, s = math.cos(a), math.sin(a)
    local t, x, y, z = 1 - c, u.X, u.Y, u.Z
    return cf(0, 0, 0, t * x * x + c, t * x * y - s * z, t * x * z + s * y, t * x * y + s * z, t * y * y + c, t * y * z - s * x, t * x * z - s * y, t * y * z + s * x, t * z * z + c)
end
local function turn(x, y, z) return product(product(axisAngle(v3(1, 0, 0), x), axisAngle(v3(0, 1, 0), y)), axisAngle(v3(0, 0, 1), z)) end
local function turnYXZ(x, y, z) return product(product(axisAngle(v3(0, 1, 0), y), axisAngle(v3(1, 0, 0), x)), axisAngle(v3(0, 0, 1), z)) end
function X.toAxis(c)
    local a = math.acos(math.clamp((c[4] + c[8] + c[12] - 1) / 2, -1, 1))
    local v = v3(c[11] - c[9], c[6] - c[10], c[7] - c[5])
    if v.Magnitude < 1e-6 then
        if a < 1 then return v3(0, 1, 0), 0 end
        v = v3(math.sqrt(math.max(0, (c[4] + 1) / 2)), math.sqrt(math.max(0, (c[8] + 1) / 2)), math.sqrt(math.max(0, (c[12] + 1) / 2)))
    end
    return v.Unit, a
end
local function look(at, to, up)
    local back = at - to
    if back.Magnitude < 1e-9 then return cf(at.X, at.Y, at.Z, 1, 0, 0, 0, 1, 0, 0, 0, 1) end
    back = back.Unit
    local right = (up or v3(0, 1, 0)):Cross(back)
    right = if right.Magnitude < 1e-6 then v3(1, 0, 0) else right.Unit
    local top = back:Cross(right)
    return cf(at.X, at.Y, at.Z, right.X, top.X, back.X, right.Y, top.Y, back.Y, right.Z, top.Z, back.Z)
end
local function moved(c, p) return cf(p.X, p.Y, p.Z, c[4], c[5], c[6], c[7], c[8], c[9], c[10], c[11], c[12]) end
function X.anglesYXZ(c) return math.asin(math.clamp(-c[9], -1, 1)), math.atan2(c[6], c[12]), math.atan2(c[7], c[8]) end
function X.anglesXYZ(c) return math.atan2(-c[9], c[12]), math.asin(math.clamp(c[6], -1, 1)), math.atan2(-c[5], c[4]) end
X.frameCalls = {
    Inverse = inverse,
    ToWorldSpace = product,
    ToObjectSpace = function(a, b) return product(inverse(a), b) end,
    PointToWorldSpace = function(c, v) return toWorld(c, needV(v, 1, 'PointToWorldSpace')) end,
    PointToObjectSpace = function(c, v) return toLocal(c, needV(v, 1, 'PointToObjectSpace')) end,
    VectorToWorldSpace = function(c, v) return rotate(c, v) end,
    VectorToObjectSpace = function(c, v) return unrotate(c, v) end,
    GetComponents = function(c) return table.unpack(c) end,
    ToEulerAnglesXYZ = X.anglesXYZ, ToEulerAnglesYXZ = X.anglesYXZ, ToOrientation = X.anglesYXZ, ToAxisAngle = X.toAxis,
    Orthonormalize = function(c) return c end,
    Lerp = function(a, b, t)
        local axis, angle = X.toAxis(product(inverse(moved(a, v3(0, 0, 0))), moved(b, v3(0, 0, 0))))
        return moved(product(moved(a, v3(0, 0, 0)), axisAngle(axis, angle * t)), a.Position:Lerp(b.Position, t))
    end,
    FuzzyEq = function(a, b, e) return (a.Position - b.Position).Magnitude < (e or 1e-5) end,
}
CFM.__index = function(c, k)
    if k == 'Position' or k == 'p' then return v3(c[1], c[2], c[3]) end
    if k == 'X' then return c[1] elseif k == 'Y' then return c[2] elseif k == 'Z' then return c[3] end
    if k == 'LookVector' then return v3(-c[6], -c[9], -c[12]) end
    if k == 'RightVector' or k == 'XVector' then return v3(c[4], c[7], c[10]) end
    if k == 'UpVector' or k == 'YVector' then return v3(c[5], c[8], c[11]) end
    if k == 'ZVector' then return v3(c[6], c[9], c[12]) end
    if k == 'Rotation' then return moved(c, v3(0, 0, 0)) end
    return X.frameCalls[k] or fail(`{tostring(k)} is not a valid member of CFrame`, 2)
end
CFM.__mul = function(a, b)
    if typeOf(a) ~= 'CFrame' then fail('attempt to perform arithmetic (mul) on ' .. typeOf(a) .. ' and CFrame', 2) end
    if typeOf(b) == 'CFrame' then return product(a, b) elseif isV(b) then return toWorld(a, b) end
    fail('attempt to perform arithmetic (mul) on CFrame and ' .. typeOf(b), 2)
end
CFM.__add = function(c, v) needV(v, 2, 'add') return moved(c, c.Position + v) end
CFM.__sub = function(c, v) needV(v, 2, 'sub') return moved(c, c.Position - v) end
CFM.__eq = function(a, b)
    for i = 1, 12 do if a[i] ~= b[i] then return false end end
    return true
end
CFM.__tostring = function(c) return table.concat(c, ', ') end
CF.new = function(x, y, z, ...)
    if x == nil then return cf(0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1) end
    if isV(x) then return if isV(y) then look(x, y) else cf(x.X, x.Y, x.Z, 1, 0, 0, 0, 1, 0, 0, 0, 1) end
    num(x, 1, 'new') num(y, 2, 'new') num(z, 3, 'new')
    if select('#', ...) == 9 then return cf(x, y, z, ...) end
    return cf(x, y, z, 1, 0, 0, 0, 1, 0, 0, 0, 1)
end
CF.identity = CF.new()
CF.Angles = function(x, y, z) return turn(num(x or 0, 1, 'Angles'), num(y or 0, 2, 'Angles'), num(z or 0, 3, 'Angles')) end
CF.fromEulerAnglesXYZ, CF.fromEulerAnglesYXZ, CF.fromOrientation = CF.Angles, turnYXZ, turnYXZ
CF.fromAxisAngle = function(v, a) return axisAngle(needV(v, 1, 'fromAxisAngle'), num(a, 2, 'fromAxisAngle')) end
CF.lookAt = function(at, to, up) return look(needV(at, 1, 'lookAt'), needV(to, 2, 'lookAt'), up) end
CF.lookAlong = function(at, way, up) return look(needV(at, 1, 'lookAlong'), at + needV(way, 2, 'lookAlong'), up) end
CF.fromMatrix = function(p, x, y, z)
    z = z or x:Cross(y)
    return cf(p.X, p.Y, p.Z, x.X, y.X, z.X, x.Y, y.Y, z.Y, x.Z, y.Z, z.Z)
end

local C3M = kind('Color3', {})
local function c3(r, g, b) return setmetatable({R = r, G = g, B = b}, C3M) end
function X.hsv(c)
    local top, low = math.max(c.R, c.G, c.B), math.min(c.R, c.G, c.B)
    local d, h = top - low, 0
    if d > 0 then
        h = if top == c.R then ((c.G - c.B) / d) % 6 elseif top == c.G then (c.B - c.R) / d + 2 else (c.R - c.G) / d + 4
    end
    return h / 6, if top > 0 then d / top else 0, top
end
C3M.__index = function(c, k)
    if k == 'r' then return c.R elseif k == 'g' then return c.G elseif k == 'b' then return c.B end
    if k == 'Lerp' then return function(s, o, t) return c3(s.R + (o.R - s.R) * t, s.G + (o.G - s.G) * t, s.B + (o.B - s.B) * t) end end
    if k == 'ToHSV' then return X.hsv end
    if k == 'ToHex' then return function(s) return string.format('%02x%02x%02x', s.R * 255 + .5, s.G * 255 + .5, s.B * 255 + .5) end end
    return fail(`{tostring(k)} is not a valid member of Color3`, 2)
end
C3M.__eq = function(a, b) return a.R == b.R and a.G == b.G and a.B == b.B end
C3M.__tostring = function(c) return `{c.R}, {c.G}, {c.B}` end
C3.new = function(r, g, b) return c3(num(r or 0, 1, 'new'), num(g or 0, 2, 'new'), num(b or 0, 3, 'new')) end
C3.fromRGB = function(r, g, b) return c3(num(r or 0, 1, 'fromRGB') / 255, num(g or 0, 2, 'fromRGB') / 255, num(b or 0, 3, 'fromRGB') / 255) end
C3.fromHSV = function(h, s, v)
    local function f(n) local k = (n + h * 6) % 6 return v - v * s * math.max(0, math.min(k, 4 - k, 1)) end
    return c3(f(5), f(3), f(1))
end
C3.fromHex = function(text)
    text = text:gsub('#', '')
    return c3(tonumber(text:sub(1, 2), 16) / 255, tonumber(text:sub(3, 4), 16) / 255, tonumber(text:sub(5, 6), 16) / 255)
end

local UDM, UD2M = kind('UDim', {}), kind('UDim2', {})
local function ud(s, o) return setmetatable({Scale = s, Offset = o}, UDM) end
local function ud2(a, b, c, d) return setmetatable({X = ud(a, b), Y = ud(c, d)}, UD2M) end
UDM.__index = function(_, k) return fail(`{tostring(k)} is not a valid member of UDim`, 2) end
UDM.__add = function(a, b) return ud(a.Scale + b.Scale, a.Offset + b.Offset) end
UDM.__sub = function(a, b) return ud(a.Scale - b.Scale, a.Offset - b.Offset) end
UDM.__eq = function(a, b) return a.Scale == b.Scale and a.Offset == b.Offset end
UD2M.__index = function(a, k)
    if k == 'Width' then return a.X elseif k == 'Height' then return a.Y end
    if k == 'Lerp' then
        return function(s, o, t)
            local function m(p, n) return p + (n - p) * t end
            return ud2(m(s.X.Scale, o.X.Scale), m(s.X.Offset, o.X.Offset), m(s.Y.Scale, o.Y.Scale), m(s.Y.Offset, o.Y.Offset))
        end
    end
    return fail(`{tostring(k)} is not a valid member of UDim2`, 2)
end
UD2M.__add = function(a, b) return ud2(a.X.Scale + b.X.Scale, a.X.Offset + b.X.Offset, a.Y.Scale + b.Y.Scale, a.Y.Offset + b.Y.Offset) end
UD2M.__sub = function(a, b) return ud2(a.X.Scale - b.X.Scale, a.X.Offset - b.X.Offset, a.Y.Scale - b.Y.Scale, a.Y.Offset - b.Y.Offset) end
UD2M.__eq = function(a, b) return a.X == b.X and a.Y == b.Y end
UD2M.__tostring = function(a) return `\{{a.X.Scale}, {a.X.Offset}}, \{{a.Y.Scale}, {a.Y.Offset}}` end
env.UDim = {new = function(s, o) return ud(num(s or 0, 1, 'new'), num(o or 0, 2, 'new')) end}
env.UDim2 = {
    new = function(a, b, c, d)
        if typeOf(a) == 'UDim' then return ud2(a.Scale, a.Offset, b.Scale, b.Offset) end
        return ud2(num(a or 0, 1, 'new'), num(b or 0, 2, 'new'), num(c or 0, 3, 'new'), num(d or 0, 4, 'new'))
    end,
    fromScale = function(x, y) return ud2(num(x or 0, 1, 'fromScale'), 0, num(y or 0, 2, 'fromScale'), 0) end,
    fromOffset = function(x, y) return ud2(0, num(x or 0, 1, 'fromOffset'), 0, num(y or 0, 2, 'fromOffset')) end,
}

-- Small records: the fields are all there is to them
local function record(name, fields)
    local meta = kind(name, {})
    meta.__index = function(_, k) return if fields[k] then nil else fail(`{tostring(k)} is not a valid member of {name}`, 2) end
    return function(t) return setmetatable(t, meta) end, meta
end
X.range, X.rangeMeta = record('NumberRange', {})
X.rangeMeta.__eq = function(a, b) return a.Min == b.Min and a.Max == b.Max end
env.NumberRange = {new = function(a, b) return X.range({Min = num(a, 1, 'new'), Max = num(b or a, 2, 'new')}) end}
X.npoint = record('NumberSequenceKeypoint', {})
X.cpoint = record('ColorSequenceKeypoint', {})
X.nseq = record('NumberSequence', {})
X.cseq = record('ColorSequence', {})
env.NumberSequenceKeypoint = {new = function(t, v, e) return X.npoint({Time = num(t, 1, 'new'), Value = num(v, 2, 'new'), Envelope = e or 0}) end}
env.ColorSequenceKeypoint = {new = function(t, c)
    if typeOf(c) ~= 'Color3' then fail('ColorSequenceKeypoint.new expects a time and a Color3', 2) end
    return X.cpoint({Time = num(t, 1, 'new'), Value = c})
end}
function X.sequence(points, what)
    if luaType(points) ~= 'table' or #points < 2 or points[1].Time ~= 0 or points[#points].Time ~= 1 then
        fail(what .. ' needs keypoints from time 0 to time 1', 3)
    end
    return points
end
env.NumberSequence = {new = function(a, b)
    if luaType(a) == 'number' then a = {env.NumberSequenceKeypoint.new(0, a), env.NumberSequenceKeypoint.new(1, b or a)} end
    return X.nseq({Keypoints = X.sequence(a, 'NumberSequence')})
end}
env.ColorSequence = {new = function(a, b)
    if typeOf(a) == 'Color3' then a = {env.ColorSequenceKeypoint.new(0, a), env.ColorSequenceKeypoint.new(1, b or a)} end
    return X.cseq({Keypoints = X.sequence(a, 'ColorSequence')})
end}

local EnumM, EnumsM, ItemM = kind('Enum', {}), kind('Enums', {}), kind('EnumItem', {})
local Enum = setmetatable({}, EnumsM)
ItemM.__index = function(i, k) return fail(`{tostring(k)} is not a valid member of "{tostring(i)}"`, 2) end
ItemM.__tostring = function(i) return `Enum.{rawget(i, 'Of')}.{rawget(i, 'Name')}` end
EnumM.__index = function(e, k)
    if k == 'GetEnumItems' then
        return function(s) local all = {} for _, i in rawget(s, 'items') do table.insert(all, i) end return all end
    end
    return rawget(e, 'items')[k] or fail(`{tostring(k)} is not a valid member of "Enum.{rawget(e, 'name')}"`, 2)
end
EnumsM.__index = function(s, k)
    local items = API.enums[k]
    if not items then fail(`{tostring(k)} is not a valid member of "Enum"`, 2) end
    local e = {name = k, items = {}}
    for name, value in items do
        local item = setmetatable({Name = name, Value = value, EnumType = false, Of = k}, ItemM)
        e.items[name] = item
    end
    rawset(s, k, setmetatable(e, EnumM))
    for _, item in e.items do rawset(item, 'EnumType', e) end
    return e
end

X.TweenInfoOf = record('TweenInfo', {})
env.TweenInfo = {new = function(t, style, way, count, back, delay)
    if style ~= nil and typeOf(style) ~= 'EnumItem' then fail('TweenInfo.new: argument #2 has to be an Enum.EasingStyle', 2) end
    if way ~= nil and typeOf(way) ~= 'EnumItem' then fail('TweenInfo.new: argument #3 has to be an Enum.EasingDirection', 2) end
    return X.TweenInfoOf({Time = num(t or 1, 1, 'new'), EasingStyle = style or Enum.EasingStyle.Quad, EasingDirection = way or Enum.EasingDirection.Out,
        RepeatCount = num(count or 0, 4, 'new'), Reverses = back == true, DelayTime = num(delay or 0, 6, 'new')})
end}
X.FontOf, X.fontMeta = record('Font', {})
X.fontMeta.__eq = function(a, b) return a.Family == b.Family and a.Weight == b.Weight and a.Style == b.Style end
env.Font = {}
env.Font.new = function(family, weight, style) return X.FontOf({Family = family, Weight = weight or Enum.FontWeight.Regular, Style = style or Enum.FontStyle.Normal, Bold = false}) end
env.Font.fromEnum = function(item) return X.FontOf({Family = 'enum:' .. item.Name, Weight = Enum.FontWeight.Regular, Style = Enum.FontStyle.Normal, Bold = false}) end
env.Font.fromName = function(name, weight, style) return env.Font.new('rbxasset://fonts/families/' .. name .. '.json', weight, style) end
X.PhysicalOf = record('PhysicalProperties', {})
env.PhysicalProperties = {new = function(a, b, c, d, e) return X.PhysicalOf({Density = if luaType(a) == 'number' then a else 1, Friction = b or .3, Elasticity = c or .5, FrictionWeight = d or 1, ElasticityWeight = e or 1}) end}
X.RectOf = record('Rect', {})
env.Rect = {new = function(a, b, c, d) return X.RectOf({Min = v2(a, b), Max = v2(c, d), Width = c - a, Height = d - b}) end}
X.RayOf = record('Ray', {})
env.Ray = {new = function(o, d) return X.RayOf({Origin = o, Direction = d, Unit = {Origin = o, Direction = if d.Magnitude > 0 then d.Unit else d}}) end}

-- Set by the script, so the names are checked and the rest is free
local function params(name, fields)
    local meta = {}
    kinds[meta] = name
    meta.__index = function(t, k)
        if k == 'AddToFilter' then
            return function(s, more) for _, x in if typeOf(more) == 'table' then more else {more} do table.insert(s.FilterDescendantsInstances, x) end end
        end
        return rawget(t, '_')[k]
    end
    meta.__newindex = function(t, k, v)
        if fields[k] == nil then fail(`{tostring(k)} is not a valid member of {name}`, 2) end
        rawget(t, '_')[k] = v
    end
    return {new = function()
        local at = table.clone(fields)
        at.FilterDescendantsInstances = {}
        return setmetatable({_ = at}, meta)
    end}
end
env.RaycastParams = params('RaycastParams', {FilterType = Enum.RaycastFilterType.Exclude, FilterDescendantsInstances = {}, IgnoreWater = false, CollisionGroup = 'Default', RespectCanCollide = false, BruteForceAllSlow = false})
env.OverlapParams = params('OverlapParams', {FilterType = Enum.RaycastFilterType.Exclude, FilterDescendantsInstances = {}, MaxParts = 0, CollisionGroup = 'Default', RespectCanCollide = false, Tolerance = 0, BruteForceAllSlow = false})

local randomMeta = kind('Random', {})
local function draw(state)
    local s = (rawget(state, 'n') * 1103515245 + 12345) % 2147483648
    rawset(state, 'n', s)
    return ((s // 65536) % 32768 + (s % 65536) / 65536) / 32768
end
randomMeta.__index = function(_, k)
    if k == 'NextNumber' then return function(s, a, b) a = a or 0 return a + draw(s) * ((b or 1) - a) end end
    if k == 'NextInteger' then return function(s, a, b) return a + math.floor(draw(s) * (b - a + 1)) end end
    if k == 'NextUnitVector' then
        return function(s) local z, t = draw(s) * 2 - 1, draw(s) * 2 * math.pi local r = math.sqrt(1 - z * z) return v3(r * math.cos(t), r * math.sin(t), z) end
    end
    if k == 'Shuffle' then return function(s, list) for i = #list, 2, -1 do local j = 1 + math.floor(draw(s) * i) list[i], list[j] = list[j], list[i] end end end
    if k == 'Clone' then return function(s) return setmetatable({n = rawget(s, 'n')}, randomMeta) end end
    return fail(`{tostring(k)} is not a valid member of Random`, 2)
end
local seed = q.seed or 7
env.Random = {new = function(n) seed += 101 return setmetatable({n = math.floor((n or seed) * 7919) % 2147483648}, randomMeta) end}
X.dice = env.Random.new()

---------------------------------------------------------------------------------------------- threads
local waits, ready, owners = {}, {}, setmetatable({}, {__mode = 'k'})
local idle = setmetatable({}, {__mode = 'k'})
local steps = 0

local function note(text, where)
    text = tostring(text)
    where = where or ctx
    if where.mute then return end
    local line = if text:find(where.name, 1, true) == 1 then text else `{where.name}: {text}`
    if not order[line] and #errors < 12 then
        order[line] = true
        table.insert(errors, line)
    end
end
local function resume(co, ...)
    local before = ctx
    ctx = owners[co] or ctx
    steps = 0
    local result = table.pack(coroutine.resume(co, ...))
    if not result[1] then note(result[2]) end
    ctx = before
    return table.unpack(result, 1, result.n)
end
local function start(fn, ...)
    local co = if luaType(fn) == 'thread' then fn else coroutine.create(fn)
    owners[co] = owners[co] or ctx
    resume(co, ...)
    return co
end
local function later(fn, ...)
    local co = if luaType(fn) == 'thread' then fn else coroutine.create(fn)
    owners[co] = owners[co] or ctx
    table.insert(ready, {co, table.pack(...)})
    return co
end
local function drain()
    local n, i = 0, 1
    while i <= #ready do
        local item = ready[i]
        ready[i] = false
        i += 1
        if coroutine.status(item[1]) == 'suspended' then resume(item[1], table.unpack(item[2], 1, item[2].n)) end
        n += 1
        if n > 20000 then
            note('Maximum event re-entrancy depth exceeded: an event keeps firing itself')
            break
        end
    end
    table.clear(ready)
end
local function pause(seconds)
    local co = coroutine.running()
    owners[co] = owners[co] or ctx
    table.insert(waits, {at = now + math.max(seconds, 0), frame = frame, since = now, co = co})
    return coroutine.yield()
end
local function callable(fn, name)
    if luaType(fn) ~= 'function' and luaType(fn) ~= 'thread' then fail(`invalid argument #1 to '{name}' (function or thread expected)`, 3) end
end
local task = {
    wait = function(t) return pause(if t == nil then 0 else num(t, 1, 'wait')) end,
    spawn = function(fn, ...) callable(fn, 'spawn') return start(fn, ...) end,
    defer = function(fn, ...) callable(fn, 'defer') return later(fn, ...) end,
    delay = function(t, fn, ...)
        num(t, 1, 'delay') callable(fn, 'delay')
        local co = if luaType(fn) == 'thread' then fn else coroutine.create(fn)
        owners[co] = ctx
        table.insert(waits, {at = now + math.max(t, 0), frame = frame, since = now, co = co, args = table.pack(...)})
        return co
    end,
    cancel = function(co)
        if luaType(co) ~= 'thread' then fail("invalid argument #1 to 'cancel' (thread expected)", 2) end
        idle[co] = true
        if coroutine.status(co) == 'suspended' then coroutine.close(co) end
    end,
    synchronize = function() end, desynchronize = function() end,
}

local SignalM, LinkM = kind('RBXScriptSignal', {}), kind('RBXScriptConnection', {})
local function signal(name) return setmetatable({list = {}, name = name}, SignalM) end
LinkM.__index = function(l, k)
    if k == 'Connected' then return rawget(l, 'on') end
    if k == 'Disconnect' then return function(s) rawset(s, 'on', false) end end
    return fail(`{tostring(k)} is not a valid member of RBXScriptConnection`, 2)
end
local function connect(s, fn, once)
    if luaType(fn) ~= 'function' then fail(`Attempt to connect failed: Passed value is not a function ({rawget(s, 'name')})`, 3) end
    local link = setmetatable({on = true, fn = fn, ctx = ctx, once = once == true}, LinkM)
    table.insert(rawget(s, 'list'), link)
    return link
end
SignalM.__index = function(s, k)
    if k == 'Connect' or k == 'ConnectParallel' then return function(self, fn) return connect(self, fn) end end
    if k == 'Once' then return function(self, fn) return connect(self, fn, true) end end
    if k == 'Wait' then
        return function(self)
            local co = coroutine.running()
            owners[co] = owners[co] or ctx
            connect(self, function(...) if not idle[co] and coroutine.status(co) == 'suspended' then resume(co, ...) end end, true)
            return coroutine.yield()
        end
    end
    return fail(`{tostring(k)} is not a valid member of RBXScriptSignal`, 2)
end
local function fire(s, ...)
    local list = rawget(s, 'list')
    if #list == 0 then return end
    local kept = {}
    for _, l in list do
        if rawget(l, 'on') and not l.ctx.off then
            local before = ctx
            ctx = l.ctx
            local args = table.pack(...)
            later(function() if rawget(l, 'on') or l.once then l.fn(table.unpack(args, 1, args.n)) end end)
            ctx = before
            if l.once then rawset(l, 'on', false) else table.insert(kept, l) end
        end
    end
    rawset(s, 'list', kept)
end

---------------------------------------------------------------------------------------------- instances
local IM = {}
kinds[IM] = 'Instance'
local services = {}
local METHODS, GET, SET = {}, {}, {}        -- METHODS[class][name], GET and SET take what is no plain value
local game, workspace, players, me
local parts, partsStale, joints, jointsStale = {}, true, {}, true
local started, tags = {}, {}
local ids = 0
local lookup = {}

local function D(x) return rawget(x, '_') end
local function isA(d, name)
    local c = d.class
    while c do
        if c == name then return true end
        c = API.classes[c].up
    end
    return false
end
local function member(class, group, key)
    local at = class .. group .. key
    local known = lookup[at]
    if known == nil then
        known = false
        local c = class
        while c do
            local found = API.classes[c][group][key]
            if found ~= nil then known = found break end
            c = API.classes[c].up
        end
        lookup[at] = known
    end
    return known
end
for _, c in API.classes do                      -- lists to sets
    for _, group in {'calls', 'events'} do
        local set = {}
        for _, name in c[group] do set[name] = true end
        c[group] = set
    end
end
local function path(x)
    local d, names = D(x), {}
    while d and d.class ~= 'DataModel' do
        table.insert(names, 1, d.props.Name)
        d = d.parent and D(d.parent)
    end
    return table.concat(names, '.')
end
IM.__tostring = function(x) return D(x).props.Name end

function X.fromText(kindName, category, text)
    if category == 'E' then
        if text then return Enum[kindName][text] end
        local low
        for _, item in Enum[kindName]:GetEnumItems() do if not low or item.Value < low.Value then low = item end end
        return low
    end
    if kindName == 'bool' then return text == 'true' end
    if kindName == 'string' or kindName == 'ContentId' or kindName == 'ProtectedString' then return text or '' end
    if table.find({'int', 'int64', 'float', 'double'}, kindName) then return tonumber(text or 0) or 0 end
    local n = {}
    for x in string.gmatch(text or '', '[%-%d%.e]+') do table.insert(n, tonumber(x) or 0) end
    if kindName == 'Vector3' then return v3(n[1] or 0, n[2] or 0, n[3] or 0) end
    if kindName == 'Vector2' then return v2(n[1] or 0, n[2] or 0) end
    if kindName == 'Color3' then return if n[3] then c3(n[1], n[2], n[3]) else c3(1, 1, 1) end
    if kindName == 'CFrame' then return CF.new() end
    if kindName == 'UDim' then return ud(n[1] or 0, n[2] or 0) end
    if kindName == 'UDim2' then return ud2(n[1] or 0, n[2] or 0, n[3] or 0, n[4] or 0) end
    if kindName == 'NumberRange' then return env.NumberRange.new(n[1] or 0, n[2] or n[1] or 0) end
    if kindName == 'NumberSequence' then return env.NumberSequence.new(n[2] or 1) end
    if kindName == 'ColorSequence' then return env.ColorSequence.new(c3(1, 1, 1)) end
    return nil
end
-- What the dump does not say
X.DEFAULTS = {
    BasePart = {Size = v3(4, 1.2, 2), CanCollide = true, CanTouch = true, CanQuery = true, CastShadow = true, Color = c3(163 / 255, 162 / 255, 165 / 255),
        Material = Enum.Material.Plastic, TopSurface = Enum.SurfaceType.Smooth, BottomSurface = Enum.SurfaceType.Smooth},
    GuiObject = {Visible = true, BackgroundColor3 = c3(163 / 255, 162 / 255, 165 / 255), ZIndex = 1, Active = false, Interactable = true, BorderSizePixel = 1},
    TextLabel = {Text = 'Label', TextSize = 14}, TextButton = {Text = 'Button', TextSize = 14}, TextBox = {Text = 'TextBox', TextSize = 14},
    ScreenGui = {Enabled = true}, BillboardGui = {Enabled = true, MaxDistance = math.huge}, SurfaceGui = {Enabled = true},
    Sound = {Volume = .5, PlaybackSpeed = 1, RollOffMaxDistance = 10000}, Constraint = {Enabled = true}, Humanoid = {MaxHealth = 100, Health = 100, WalkSpeed = 16, JumpHeight = 7.2, JumpPower = 50, UseJumpPower = true},
    WeldConstraint = {Enabled = true}, JointInstance = {Enabled = true}, Workspace = {Gravity = 196.2, FallenPartsDestroyHeight = -500},
    Players = {RespawnTime = 5, CharacterAutoLoads = true, MaxPlayers = 12}, Camera = {FieldOfView = 70, CameraType = Enum.CameraType.Custom, ViewportSize = v2(1280, 720)},
    BaseScript = {Enabled = true}, Tool = {CanBeDropped = true, RequiresHandle = true, Enabled = true}, Explosion = {BlastRadius = 4, BlastPressure = 500000, DestroyJointRadiusPercent = 1},
    PostEffect = {Enabled = true}, ClickDetector = {MaxActivationDistance = 32}, StarterPlayer = {CharacterUseJumpPower = false, CharacterJumpHeight = 7.2, CharacterWalkSpeed = 16, CharacterJumpPower = 50},
}
local plain = {}
local function default(class, prop, info)
    local at = class .. '.' .. prop
    if plain[at] == nil then
        local c, value = class, nil
        while c and value == nil do
            value = X.DEFAULTS[c] and X.DEFAULTS[c][prop]
            c = API.classes[c].up
        end
        if value == nil then value = X.fromText(info[2], info[1], info[3]) end
        plain[at] = if value == nil then false else {value}
    end
    return if plain[at] then plain[at][1] else nil
end

function X.convert(info, value, where, prop)
    local category, want = info[1], info[2]
    local got = typeOf(value)
    if category == 'C' then
        if value ~= nil and (got ~= 'Instance' or API.classes[want] and not isA(D(value), want)) then
            fail(`Unable to assign property {prop}. {want} expected, got {if got == 'Instance' then D(value).class else got} ({where})`, 4)
        end
        return value
    elseif category == 'E' then
        if got == 'string' then value = Enum[want][value] got = 'EnumItem' elseif got == 'number' then
            for _, item in Enum[want]:GetEnumItems() do if item.Value == value then return item end end
        end
        if got ~= 'EnumItem' or rawget(value, 'Of') ~= want then fail(`Unable to assign property {prop}. Enum.{want} expected, got {tostring(value)} ({where})`, 4) end
        return value
    end
    if want == 'bool' then want = 'boolean' elseif want == 'float' or want == 'double' or want == 'int' or want == 'int64' then want = 'number' elseif want == 'ContentId' or want == 'ProtectedString' then want = 'string' end
    if want == 'string' and got == 'number' then return tostring(value) end
    if want == 'number' and got == 'string' and tonumber(value) then return tonumber(value) end
    if want == 'Content' or value == nil and (want == 'PhysicalProperties' or want == 'BrickColor') then return value end
    if got ~= want then fail(`Unable to assign property {prop}. {want} expected, got {got} ({where})`, 4) end
    if info[2] == 'int' or info[2] == 'int64' then return math.floor(value) end
    if got == 'number' and value ~= value then fail(`{prop} of {where} was set to NaN`, 4) end
    return value
end

local function sig(d, name)
    local s = d.signals[name]
    if not s then
        s = signal(name)
        d.signals[name] = s
    end
    return s
end
local function changed(x, prop)
    local d = D(x)
    if d.signals['.' .. prop] then fire(d.signals['.' .. prop]) end
    if d.signals.Changed then
        if isA(d, 'ValueBase') then
            if prop == 'Value' then fire(d.signals.Changed, d.props.Value) end
        else
            fire(d.signals.Changed, prop)
        end
    end
end
local function hidden(d) return ctx.side == 'server' and d.near or ctx.side == 'client' and d.seen and d.seen.gone end
local function under(d, top)
    while d do
        if d.self == top then return true end
        d = d.parent and D(d.parent)
    end
    return false
end
-- Does a LocalScript own this, or does its change stay on that one screen? The body of the player is his client's.
local function mine(d)
    while d do
        if d.near or d.class == 'PlayerGui' or d.class == 'PlayerScripts' or d.class == 'Backpack' or d.class == 'Camera' then return true end
        if me and D(me).props.Character == d.self then return true end
        d = d.parent and D(d.parent)
    end
    return false
end

local function get(x, k)
    local d = D(x)
    local seen = ctx.side == 'client' and d.seen
    if seen and seen[k] ~= nil then return seen[k] end
    local v = d.props[k]
    if v ~= nil then return v end
    local info = member(d.class, 'props', k)
    if info then return default(d.class, k, info) end
    return nil
end
local function put(x, k, value)                 -- by the engine, or after all checks
    local d = D(x)
    if d.props[k] == value and d.set[k] then return end
    d.props[k] = value
    if d.seen then d.seen[k] = nil end
    changed(x, k)
end

IM.__index = function(x, k)
    local d = D(x)
    if k == 'Parent' then return d.parent end
    if k == 'ClassName' then return d.class end
    if luaType(k) ~= 'string' then fail(`invalid argument #2 (string expected, got {typeOf(k)})`, 2) end
    local info = member(d.class, 'props', k)
    if info then
        local c = d.class
        while c do
            local special = GET[c] and GET[c][k]
            if special then return special(x, d) end
            c = API.classes[c].up
        end
        return get(x, k)
    end
    local c = d.class
    while c do
        if METHODS[c] and METHODS[c][k] then return METHODS[c][k] end
        c = API.classes[c].up
    end
    if member(d.class, 'events', k) then
        if running and d.parent and (d.class == 'Tool' and under(d, services.StarterPack) or isA(d, 'GuiBase') and under(d, services.StarterGui)) then
            note(`{d.props.Name} in {if d.class == 'Tool' then 'StarterPack' else 'StarterGui'} is only the template, so its {k} never fires. ` .. (if d.class == 'Tool' then 'Put the script into the tool: "=== server Hit in ' .. d.props.Name .. '", tool = script.Parent' else 'Use the copy in player.PlayerGui'))
        end
        return sig(d, k)
    end
    for _, child in d.children do
        local cd = D(child)
        if cd.props.Name == k and not hidden(cd) then return child end
    end
    local better = member(d.class, 'old', k)
    if better then fail(`{k} of {d.class} is deprecated{if better ~= '' and better ~= k then ', use ' .. better else ''}`, 2) end
    if member(d.class, 'calls', k) then fail(`{d.class}:{k} can't be tried out here, use something simpler`, 2) end
    fail(`{k} is not a valid member of {d.class} "{path(x)}"`, 2)
end
local setParent
IM.__newindex = function(x, k, value)
    local d = D(x)
    if k == 'Parent' then return setParent(x, value) end
    local info = member(d.class, 'props', k)
    if not info then
        local better = member(d.class, 'old', k)
        if better then fail(`{k} of {d.class} is deprecated{if better ~= '' and better ~= k then ', use ' .. better else ''}`, 2) end
        if member(d.class, 'calls', k) and (k == 'OnServerInvoke' or k == 'OnClientInvoke' or k == 'OnInvoke') then
            d.props[k] = {value, ctx}
            return
        end
        fail(`{tostring(k)} is not a valid member of {d.class} "{path(x)}"`, 2)
    end
    if info[4] then fail(`Unable to assign property {k}. Property is read only ({path(x)})`, 2) end
    value = X.convert(info, value, path(x), k)
    if ctx.side == 'client' and not d.near and not mine(d) then
        if isA(d, 'ValueBase') and me and under(d, me) then
            note(`{path(x)} is changed in a LocalScript, so the server and the other players never see it`)
        end
        d.seen = d.seen or {}
        d.seen[k] = value
        if k == 'CFrame' then d.seen.Position = nil elseif k == 'Position' then d.seen.CFrame = moved(get(x, 'CFrame'), value) end
        changed(x, k)
        return
    end
    if running and ctx.side == 'client' and not ctx.mute and me and D(me).props.Character and under(d, D(me).props.Character) then      -- his body moves for all, but what his LocalScript paints or bends on it stays with him
        if isA(d, 'JointInstance') or isA(d, 'BasePart') and (k == 'Color' or k == 'Transparency' or k == 'Material' or k == 'Size') or (d.class == 'Trail' or d.class == 'ParticleEmitter' or isA(d, 'Light')) then d.alone = true end
    end
    if not running then
        d.set[k] = true
        if k == 'Position' or k == 'Orientation' or k == 'Rotation' then d.set.CFrame = true end
    end
    local c = d.class
    while c do
        local special = SET[c] and SET[c][k]
        if special then return special(x, value, d) end
        c = API.classes[c].up
    end
    put(x, k, value)
end

local function new(class, name)
    ids += 1
    local x = setmetatable({}, IM)
    rawset(x, '_', {self = x, class = class, props = {Name = name or class}, set = {}, attrs = {}, children = {}, signals = {}, tags = {}, id = ids, near = ctx.side == 'client' and running})
    return x
end
env.Instance = {new = function(class, parent)
    local info = API.classes[class]
    if not info or not info.make then fail(`Unable to create an Instance of type "{tostring(class)}" here`, 2) end
    local x = new(class)
    if parent then x.Parent = parent end
    return x
end}
IM.__metatable = nil

local function each(x, fn)
    fn(x)
    for _, child in table.clone(D(x).children) do each(child, fn) end
end
local function inGame(d) return under(d, game) end
local tryStart                                  -- below, with the scripts
function setParent(x, parent)
    local d = D(x)
    if d.locked then fail(`The Parent property of {d.props.Name} is locked, current parent: NULL, new parent {tostring(parent)}`, 3) end
    if parent ~= nil and typeOf(parent) ~= 'Instance' then fail(`invalid argument #3 (Instance expected, got {typeOf(parent)})`, 3) end
    if parent == d.parent then return end
    if parent == nil and running then
        each(x, function(y)
            local yd = D(y)
            if yd.class == 'Sound' and yd.playing and now - yd.played < .2 and get(y, 'SoundId') ~= '' then
                note(`nobody hears {yd.props.Name}: {d.props.Name} is taken away right after Play(). Hide it instead (Transparency = 1, CanCollide and CanTouch = false), or play the sound from something that stays`)
            end
        end)
    end
    if ctx.side == 'client' and not d.near and not mine(d) and running then
        d.seen = d.seen or {}
        d.seen.gone = parent == nil
        return
    end
    if parent and under(D(parent), x) then fail(`Attempt to set {path(parent)} as its own ancestor`, 3) end
    local old = d.parent
    if old then
        local list = D(old).children
        table.remove(list, table.find(list, x))
        fire(sig(D(old), 'ChildRemoved'), x)
    end
    d.parent = parent
    partsStale, jointsStale = true, true
    if parent then
        table.insert(D(parent).children, x)
        fire(sig(D(parent), 'ChildAdded'), x)
        local up = parent
        while up do
            local s = D(up).signals.DescendantAdded
            if s then each(x, function(y) fire(s, y) end) end
            up = D(up).parent
        end
        if running then each(x, tryStart) end
    end
    if d.signals.AncestryChanged then fire(d.signals.AncestryChanged, x, parent) end
    each(x, function(y) if y ~= x and D(y).signals.AncestryChanged then fire(D(y).signals.AncestryChanged, x, parent) end end)
    changed(x, 'Parent')
end
local function destroy(x)
    local d = D(x)
    if ctx.side == 'client' and running and not d.near and not mine(d) then
        d.seen = d.seen or {}
        d.seen.gone = true
        return
    end
    if d.locked then return end
    if d.signals.Destroying then fire(d.signals.Destroying) end
    setParent(x, nil)
    d.locked = true
    if d.script then d.script.off = true end
    for name, s in d.signals do if name ~= 'Destroying' and name ~= 'AncestryChanged' then rawset(s, 'list', {}) end end
    for _, child in table.clone(d.children) do destroy(child) end
end

local function visible(list)
    local all = {}
    for _, x in list do if not hidden(D(x)) then table.insert(all, x) end end
    return all
end
local function copy(x, map)
    local d = D(x)
    local y = new(d.class, d.props.Name)
    local e = D(y)
    for k, v in d.props do e.props[k] = v end
    if ctx.side == 'client' and d.seen then for k, v in d.seen do if k ~= 'gone' then e.props[k] = v end end end
    for k in d.set do e.set[k] = true end
    for k, v in d.attrs do e.attrs[k] = v end
    for k in d.tags do e.tags[k] = true end
    map[x] = y
    for _, child in d.children do
        local c = copy(child, map)
        D(c).parent = y
        table.insert(e.children, c)
    end
    return y
end
local function clone(x)
    local map = {}
    local y = copy(x, map)
    for _, c in map do
        for k, v in D(c).props do if typeOf(v) == 'Instance' and map[v] then D(c).props[k] = map[v] end end
    end
    return y
end
local function find(x, test, deep)
    for _, child in D(x).children do
        if not hidden(D(child)) then
            if test(D(child)) then return child end
            local more = deep and find(child, test, true)
            if more then return more end
        end
    end
    return nil
end
local function text1(name, call)
    if luaType(name) ~= 'string' then fail(`Argument 1 missing or nil: {call} needs a name, got {typeOf(name)}`, 3) end
end

METHODS.Instance = {
    FindFirstChild = function(x, name, deep) text1(name, 'FindFirstChild') return find(x, function(d) return d.props.Name == name end, deep) end,
    FindFirstDescendant = function(x, name) return find(x, function(d) return d.props.Name == name end, true) end,
    FindFirstChildOfClass = function(x, name) text1(name, 'FindFirstChildOfClass') return find(x, function(d) return d.class == name end) end,
    FindFirstChildWhichIsA = function(x, name, deep) text1(name, 'FindFirstChildWhichIsA') return find(x, function(d) return isA(d, name) end, deep) end,
    FindFirstAncestor = function(x, name)
        local p = D(x).parent
        while p and D(p).props.Name ~= name do p = D(p).parent end
        return p
    end,
    FindFirstAncestorOfClass = function(x, name)
        local p = D(x).parent
        while p and D(p).class ~= name do p = D(p).parent end
        return p
    end,
    FindFirstAncestorWhichIsA = function(x, name)
        local p = D(x).parent
        while p and not isA(D(p), name) do p = D(p).parent end
        return p
    end,
    WaitForChild = function(x, name, limit)
        text1(name, 'WaitForChild')
        local since, warned = now, false
        while true do
            local child = find(x, function(d) return d.props.Name == name end)
            if child then return child end
            if not running then fail(`WaitForChild("{name}") while building: {path(x)} has no {name}`, 2) end
            if limit and now - since >= limit then return nil end
            if not warned and now - since > 5 then
                warned = true
                local near = {}
                for i, c in D(x).children do if i <= 12 then table.insert(near, D(c).props.Name) end end
                note(`Infinite yield possible on '{path(x)}:WaitForChild("{name}")'. In it there {if #near == 0 then 'is nothing' else 'are only: ' .. table.concat(near, ', ')}`)
            end
            pause(0)
        end
    end,
    GetChildren = function(x) return visible(D(x).children) end,
    GetDescendants = function(x)
        local all = {}
        local function walk(y) for _, c in D(y).children do if not hidden(D(c)) then table.insert(all, c) walk(c) end end end
        walk(x)
        return all
    end,
    IsA = function(x, name) text1(name, 'IsA') return isA(D(x), name) end,
    IsDescendantOf = function(x, top) return x ~= top and (if top == nil then not inGame(D(x)) else under(D(x), top)) end,
    IsAncestorOf = function(x, y) return x ~= y and under(D(y), x) end,
    GetFullName = path,
    Destroy = destroy,
    ClearAllChildren = function(x) for _, c in table.clone(D(x).children) do destroy(c) end end,
    Clone = clone,
    GetAttribute = function(x, k)
        local d = D(x)
        if ctx.side == 'client' and d.seen and d.seen.attrs and d.seen.attrs[k] ~= nil then return d.seen.attrs[k] end
        return d.attrs[k]
    end,
    GetAttributes = function(x) return table.clone(D(x).attrs) end,
    SetAttribute = function(x, k, v)
        local d = D(x)
        text1(k, 'SetAttribute')
        if typeOf(v) == 'table' or typeOf(v) == 'Instance' or typeOf(v) == 'function' then fail(`{typeOf(v)} is not a supported attribute type`, 2) end
        if ctx.side == 'client' and not d.near and not mine(d) and running then
            d.seen = d.seen or {}
            d.seen.attrs = d.seen.attrs or {}
            d.seen.attrs[k] = v
        else
            if d.attrs[k] == v then return end
            d.attrs[k] = v
            if d.seen and d.seen.attrs then d.seen.attrs[k] = nil end
        end
        if d.signals['@' .. k] then fire(d.signals['@' .. k]) end
        if d.signals.AttributeChanged then fire(d.signals.AttributeChanged, k) end
    end,
    GetAttributeChangedSignal = function(x, k) return sig(D(x), '@' .. k) end,
    GetPropertyChangedSignal = function(x, k)
        if not member(D(x).class, 'props', k) then fail(`{tostring(k)} is not a valid property name of {D(x).class}`, 2) end
        return sig(D(x), '.' .. k)
    end,
    AddTag = function(x, t)
        D(x).tags[t] = true
        if tags[t] then fire(tags[t].added, x) end
    end,
    RemoveTag = function(x, t) D(x).tags[t] = nil if tags[t] then fire(tags[t].removed, x) end end,
    HasTag = function(x, t) return D(x).tags[t] == true end,
    GetTags = function(x) local all = {} for t in D(x).tags do table.insert(all, t) end return all end,
    GetDebugId = function(x) return tostring(D(x).id) end,
}

---------------------------------------------------------------------------------------------- parts
local function refresh()
    if partsStale then
        table.clear(parts)
        each(workspace, function(x) if isA(D(x), 'BasePart') and D(x).class ~= 'Terrain' then table.insert(parts, x) end end)
        partsStale = false
    end
    return parts
end
local function frameOf(x) return get(x, 'CFrame') end
local function sizeOf(x) return get(x, 'Size') end
-- Everything joined to a part, the part itself first
local function joined(x)
    if jointsStale then
        joints = {}
        each(game, function(j)
            local d = D(j)
            if (d.class == 'WeldConstraint' or isA(d, 'JointInstance')) and d.props.Enabled ~= false and inGame(d) then
                local a, b = d.props.Part0, d.props.Part1
                if a and b and a ~= b then
                    joints[a], joints[b] = joints[a] or {}, joints[b] or {}
                    table.insert(joints[a], b)
                    table.insert(joints[b], a)
                end
            end
        end)
        jointsStale = false
    end
    if not joints[x] then return {x} end
    local all, seen, i = {x}, {[x] = true}, 1
    while all[i] do
        for _, y in joints[all[i]] or {} do if not seen[y] then seen[y] = true table.insert(all, y) end end
        i += 1
    end
    return all
end
local bodies = {}                               -- by root part: how it moves
local function rootOf(x)
    local all = joined(x)
    local best, size = x, -1
    for _, p in all do
        local s = sizeOf(p)
        local n = s.X * s.Y * s.Z + (if get(p, 'Anchored') then 1e9 else 0) + (if D(p).props.Name == 'HumanoidRootPart' then 1e8 else 0) + (if get(p, 'Massless') then -1e6 else 0)
        if n > size then best, size = p, n end
    end
    return best, all
end
local function square(c)                         -- thousands of small turns bend a rotation, and a bent one runs away
    local a, b = v3(c[4], c[7], c[10]), v3(c[5], c[8], c[11])
    if math.abs(a:Dot(a) - 1) + math.abs(b:Dot(b) - 1) + math.abs(a:Dot(b)) < 1e-9 then return c end
    a = a.Unit
    b = (b - a * a:Dot(b)).Unit
    local z = a:Cross(b)
    return cf(c[1], c[2], c[3], a.X, b.X, z.X, a.Y, b.Y, z.Y, a.Z, b.Z, z.Z)
end
local function place(x, c)
    local d = D(x)
    c = square(c)
    d.props.CFrame = c
    d.props.Position = nil
    if d.seen then d.seen.CFrame = nil end
    if d.signals['.CFrame'] or d.signals['.Position'] or d.signals.Changed then changed(x, 'CFrame') changed(x, 'Position') end
end
local function carry(x, c)                      -- the whole assembly
    local all = joined(x)
    if #all > 1 then
        local by = product(c, inverse(frameOf(x)))
        for _, p in all do if p ~= x then place(p, product(by, frameOf(p))) end end
    end
    place(x, c)
end
local function bodyOf(x)
    local root = rootOf(x)
    bodies[root] = bodies[root] or {v = v3(0, 0, 0), w = v3(0, 0, 0)}
    return bodies[root], root
end
local function moveAlone(x, c)
    place(x, c)
    if D(x).set then D(x).set.CFrame = D(x).set.CFrame or not running end
end
GET.BasePart = {
    Position = function(x) return frameOf(x).Position end,
    CFrame = function(x) return get(x, 'CFrame') end,
    Orientation = function(x) local a, b, c = X.anglesYXZ(frameOf(x)) return v3(math.deg(a), math.deg(b), math.deg(c)) end,
    Rotation = function(x) local a, b, c = X.anglesXYZ(frameOf(x)) return v3(math.deg(a), math.deg(b), math.deg(c)) end,
    AssemblyLinearVelocity = function(x) return if get(x, 'Anchored') then get(x, 'AssemblyLinearVelocity') else bodyOf(x).v end,
    AssemblyAngularVelocity = function(x) return if get(x, 'Anchored') then get(x, 'AssemblyAngularVelocity') else bodyOf(x).w end,
    AssemblyRootPart = function(x) return (rootOf(x)) end,
    AssemblyMass = function(x)
        local root, all = rootOf(x)
        if D(root).props.Name == 'HumanoidRootPart' then return 13.6 end
        local mass = 0
        for _, p in all do if not get(p, 'Massless') then mass += p:GetMass() end end
        return mass
    end,
    Mass = function(x) return x:GetMass() end,
    PivotOffset = function(x) return get(x, 'PivotOffset') end,
    BrickColor = function() fail('BrickColor is not used here, use Color with Color3.fromRGB', 3) end,
}
SET.BasePart = {
    Position = function(x, v) moveAlone(x, moved(frameOf(x), v)) end,
    Orientation = function(x, v) local p = frameOf(x).Position moveAlone(x, moved(turnYXZ(math.rad(v.X), math.rad(v.Y), math.rad(v.Z)), p)) end,
    Rotation = function(x, v) local p = frameOf(x).Position moveAlone(x, moved(turn(math.rad(v.X), math.rad(v.Y), math.rad(v.Z)), p)) end,
    CFrame = function(x, c) carry(x, c) end,
    Size = function(x, v) put(x, 'Size', v3(math.max(v.X, .05), math.max(v.Y, .05), math.max(v.Z, .05))) end,
    Anchored = function(x, v)
        put(x, 'Anchored', v)
        if not v and running then bodyOf(x).v = v3(0, 0, 0) end
    end,
    AssemblyLinearVelocity = function(x, v)
        if get(x, 'Anchored') or not running then return put(x, 'AssemblyLinearVelocity', v) end
        local b = bodyOf(x)
        b.v, b.kick, b.rest = v, true, false
    end,
    AssemblyAngularVelocity = function(x, v)
        if get(x, 'Anchored') or not running then return put(x, 'AssemblyAngularVelocity', v) end
        bodyOf(x).w = v
    end,
    BrickColor = function() fail('BrickColor is not used here, use Color with Color3.fromRGB', 3) end,
}
METHODS.BasePart = {
    GetMass = function(x) local s = sizeOf(x) return s.X * s.Y * s.Z * .7 end,
    ApplyImpulse = function(x, v)
        local b, root = bodyOf(x)
        local mass = 0
        for _, p in joined(root) do mass += p:GetMass() end
        if D(root).props.Name == 'HumanoidRootPart' then mass = 13.6 end
        b.v, b.kick, b.rest = b.v + v / mass, true, false
    end,
    ApplyAngularImpulse = function(x, v) local b = bodyOf(x) b.w += v / x:GetMass() end,
    GetTouchingParts = function() fail('GetTouchingParts is not reliable, use workspace:GetPartsInPart', 2) end,
    SetNetworkOwner = function(x) if get(x, 'Anchored') then fail('Network Ownership API cannot be called on Anchored parts', 2) end end,
    SetNetworkOwnershipAuto = function() end,
    GetNetworkOwner = function() return nil end,
    CanCollideWith = function(x, y) return get(x, 'CanCollide') and get(y, 'CanCollide') end,
    GetClosestPointOnSurface = function(x, p)
        local s, l = sizeOf(x) / 2, toLocal(frameOf(x), p)
        return toWorld(frameOf(x), v3(math.clamp(l.X, -s.X, s.X), math.clamp(l.Y, -s.Y, s.Y), math.clamp(l.Z, -s.Z, s.Z)))
    end,
    GetConnectedParts = joined,
}
-- Models and parts have a pivot
local function bounds(x)
    local low, high
    each(x, function(p)
        if isA(D(p), 'BasePart') then
            local c, s = frameOf(p), sizeOf(p) / 2
            local r = v3(math.abs(c[4]) * s.X + math.abs(c[5]) * s.Y + math.abs(c[6]) * s.Z, math.abs(c[7]) * s.X + math.abs(c[8]) * s.Y + math.abs(c[9]) * s.Z,
                math.abs(c[10]) * s.X + math.abs(c[11]) * s.Y + math.abs(c[12]) * s.Z)
            low = if low then low:Min(c.Position - r) else c.Position - r
            high = if high then high:Max(c.Position + r) else c.Position + r
        end
    end)
    return low, high
end
METHODS.PVInstance = {
    GetPivot = function(x)
        if isA(D(x), 'BasePart') then return product(frameOf(x), get(x, 'PivotOffset')) end
        local first = get(x, 'PrimaryPart')
        if first then return frameOf(first) end
        if D(x).pivot then return D(x).pivot end
        local low, high = bounds(x)
        return CF.new(if low then (low + high) / 2 else v3(0, 0, 0))
    end,
    PivotTo = function(x, c)
        if typeOf(c) ~= 'CFrame' then fail(`PivotTo needs a CFrame, got {typeOf(c)}`, 2) end
        local by = product(c, inverse(x:GetPivot()))
        if isA(D(x), 'BasePart') then return carry(x, product(by, frameOf(x))) end
        each(x, function(p)
            if isA(D(p), 'BasePart') then
                place(p, product(by, frameOf(p)))
                if not running then D(p).set.CFrame = true end
            end
        end)
        D(x).pivot = c
    end,
}
METHODS.Model = {
    GetBoundingBox = function(x)
        local low, high = bounds(x)
        return CF.new(if low then (low + high) / 2 else v3(0, 0, 0)), if low then high - low else v3(0, 0, 0)
    end,
    GetExtentsSize = function(x) local low, high = bounds(x) return if low then high - low else v3(0, 0, 0) end,
    MoveTo = function(x, p) x:PivotTo(moved(x:GetPivot(), p)) end,
    TranslateBy = function(x, v) x:PivotTo(x:GetPivot() + v) end,
    GetScale = function(x) return D(x).scale or 1 end,
    ScaleTo = function(x, s)
        local by, c = s / (D(x).scale or 1), x:GetPivot()
        each(x, function(p)
            if isA(D(p), 'BasePart') then
                put(p, 'Size', sizeOf(p) * by)
                place(p, moved(frameOf(p), c.Position + (frameOf(p).Position - c.Position) * by))
                if not running then D(p).set.Size, D(p).set.CFrame = true, true end
            end
        end)
        D(x).scale = s
    end,
}
GET.Model = {WorldPivot = function(x) return x:GetPivot() end}
SET.Model = {WorldPivot = function(x, c) D(x).pivot = c end}
GET.Attachment = {
    WorldCFrame = function(x) return product(frameOf(D(x).parent), get(x, 'CFrame')) end,
    WorldPosition = function(x) return product(frameOf(D(x).parent), get(x, 'CFrame')).Position end,
    Position = function(x) return get(x, 'CFrame').Position end,
}
SET.Attachment = {
    Position = function(x, v) put(x, 'CFrame', moved(get(x, 'CFrame'), v)) end,
    Orientation = function(x, v) put(x, 'CFrame', moved(turnYXZ(math.rad(v.X), math.rad(v.Y), math.rad(v.Z)), get(x, 'CFrame').Position)) end,
}
local function stale(x, v, name) put(x, name, v) jointsStale = true end
SET.WeldConstraint = {Part0 = function(x, v) stale(x, v, 'Part0') end, Part1 = function(x, v) stale(x, v, 'Part1') end, Enabled = function(x, v) stale(x, v, 'Enabled') end}
local function snap(x)                          -- a Weld or Motor6D puts Part1 where its two frames say
    local a, b = get(x, 'Part0'), get(x, 'Part1')
    jointsStale = true
    if a and b then
        local want = product(product(frameOf(a), get(x, 'C0')), inverse(get(x, 'C1')))
        jointsStale = false
        local kept = joints
        joints = {}                             -- all that hangs on Part1 comes along, Part0 stays
        each(game, function(j)
            local d = D(j)
            if j ~= x and (d.class == 'WeldConstraint' or isA(d, 'JointInstance')) and d.props.Part0 and d.props.Part1 then
                joints[d.props.Part0], joints[d.props.Part1] = joints[d.props.Part0] or {}, joints[d.props.Part1] or {}
                table.insert(joints[d.props.Part0], d.props.Part1)
                table.insert(joints[d.props.Part1], d.props.Part0)
            end
        end)
        if not table.find(joined(b), a) then
            carry(b, want)
            if not running then D(b).set.CFrame = true end
        end
        joints, jointsStale = kept, true
    end
end
SET.JointInstance = {
    Part0 = function(x, v) put(x, 'Part0', v) snap(x) end, Part1 = function(x, v) put(x, 'Part1', v) snap(x) end,
    C0 = function(x, v) put(x, 'C0', v) snap(x) end, C1 = function(x, v) put(x, 'C1', v) snap(x) end,
    Enabled = function(x, v) stale(x, v, 'Enabled') end,
}

---------------------------------------------------------------------------------------------- space
-- Where a ray enters a part: how far (0 to 1) and which way that face looks
local function enter(x, from, way)
    local c, s = frameOf(x), sizeOf(x) / 2
    local o, w = toLocal(c, from), unrotate(c, way)
    local near, far, face = -math.huge, math.huge, nil
    for _, a in {'X', 'Y', 'Z'} do
        if math.abs(w[a]) < 1e-9 then
            if math.abs(o[a]) > s[a] then return nil end
        else
            local t1, t2 = (-s[a] - o[a]) / w[a], (s[a] - o[a]) / w[a]
            local sign = -1
            if t1 > t2 then t1, t2, sign = t2, t1, 1 end
            if t1 > near then near, face = t1, v3(if a == 'X' then sign else 0, if a == 'Y' then sign else 0, if a == 'Z' then sign else 0) end
            far = math.min(far, t2)
        end
    end
    if D(x).class == 'WedgePart' then           -- the slope runs from the low front to the high back
        local n = v3(0, s.Z, -s.Y)
        local top, along = -(o:Dot(n)), w:Dot(n)
        if math.abs(along) < 1e-9 then
            if top < 0 then return nil end
        elseif along < 0 then
            if top / along > near then near, face = top / along, n.Unit end
        else
            far = math.min(far, top / along)
        end
    end
    if near > far or near < 0 or near > 1 then return nil end
    return near, rotate(c, face)
end
local function radius(x) return sizeOf(x).Magnitude / 2 end
local function shut(list, p)                    -- does a filter list cover this part
    for _, top in list do if typeOf(top) == 'Instance' and under(D(p), top) then return true end end
    return false
end
local function cast(from, way, test)
    local best, hit, face
    local long, mid = way.Magnitude, from + way / 2
    for _, p in refresh() do
        local at = frameOf(p)
        local reach = radius(p) + long / 2
        local dx, dy, dz = at[1] - mid.X, at[2] - mid.Y, at[3] - mid.Z
        if dx * dx + dy * dy + dz * dz <= reach * reach and not hidden(D(p)) and test(p) then
            local t, n = enter(p, from, way)
            if t and (not best or t < best) then best, hit, face = t, p, n end
        end
    end
    return best, hit, face
end
function X.corners(c, s)
    local list = {}
    for x = -1, 1, 2 do for y = -1, 1, 2 do for z = -1, 1, 2 do table.insert(list, toWorld(c, v3(x * s.X, y * s.Y, z * s.Z))) end end end
    return list
end
-- Two turned boxes: they are apart if one of the axes keeps them apart
local function overlap(c1, s1, c2, s2)
    local d = v3(c2[1] - c1[1], c2[2] - c1[2], c2[3] - c1[3])
    local r = s1.Magnitude + s2.Magnitude
    if d.X * d.X + d.Y * d.Y + d.Z * d.Z > r * r then return false end
    local function apart(ax, ay, az)
        local n = ax * ax + ay * ay + az * az
        if n < 1e-8 then return false end
        local reach = math.abs(ax * c1[4] + ay * c1[7] + az * c1[10]) * s1.X + math.abs(ax * c1[5] + ay * c1[8] + az * c1[11]) * s1.Y + math.abs(ax * c1[6] + ay * c1[9] + az * c1[12]) * s1.Z
            + math.abs(ax * c2[4] + ay * c2[7] + az * c2[10]) * s2.X + math.abs(ax * c2[5] + ay * c2[8] + az * c2[11]) * s2.Y + math.abs(ax * c2[6] + ay * c2[9] + az * c2[12]) * s2.Z
        return math.abs(ax * d.X + ay * d.Y + az * d.Z) > reach
    end
    for i = 4, 6 do
        if apart(c1[i], c1[i + 3], c1[i + 6]) or apart(c2[i], c2[i + 3], c2[i + 6]) then return false end
    end
    for i = 4, 6 do
        for j = 4, 6 do
            local ax, ay, az, bx, by, bz = c1[i], c1[i + 3], c1[i + 6], c2[j], c2[j + 3], c2[j + 6]
            if apart(ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx) then return false end
        end
    end
    return true
end
function X.passes(filter, p)
    if not filter then return true end
    if filter.RespectCanCollide and not get(p, 'CanCollide') then return false end
    local listed = shut(filter.FilterDescendantsInstances, p)
    return if filter.FilterType.Name == 'Include' then listed else not listed
end
local function inside(c, half, filter, skip)
    local all = {}
    for _, p in refresh() do
        if p ~= skip and get(p, 'CanQuery') and not hidden(D(p)) and X.passes(filter, p) and overlap(c, half, frameOf(p), sizeOf(p) / 2) then table.insert(all, p) end
    end
    return all
end
X.resultOf = record('RaycastResult', {})
METHODS.WorldRoot = {
    Raycast = function(_, from, way, filter)
        needV(from, 1, 'Raycast') needV(way, 2, 'Raycast')
        if way.Magnitude == 0 then return nil end
        local t, hit, n = cast(from, way, function(p) return get(p, 'CanQuery') and X.passes(filter, p) end)
        if not hit then return nil end
        return X.resultOf({Instance = hit, Position = from + way * t, Normal = n, Distance = way.Magnitude * t, Material = get(hit, 'Material')})
    end,
    GetPartBoundsInBox = function(_, c, size, filter) return inside(c, needV(size, 2, 'GetPartBoundsInBox') / 2, filter) end,
    GetPartBoundsInRadius = function(_, p, r, filter)
        local all = {}
        for _, x in inside(CF.new(p), v3(r, r, r), filter) do
            if (METHODS.BasePart.GetClosestPointOnSurface(x, p) - p).Magnitude <= r then table.insert(all, x) end
        end
        return all
    end,
    GetPartsInPart = function(_, x, filter) return inside(frameOf(x), sizeOf(x) / 2, filter, x) end,
    Blockcast = function(_, c, _, way, filter) return workspace:Raycast(c.Position, way, filter) end,
    Spherecast = function(_, p, _, way, filter) return workspace:Raycast(p, way, filter) end,
}
METHODS.Workspace = {GetServerTimeNow = function() return 1.8e9 + now end, GetRealPhysicsFPS = function() return 60 end}
GET.Workspace = {DistributedGameTime = function() return now end}

---------------------------------------------------------------------------------------------- characters
local humans = {}                               -- Humanoid: its state
local StateOf = {}
local function humanOf(model) return model and find(model, function(d) return d.class == 'Humanoid' end) end
local function enterState(hu, name)
    local h = humans[hu]
    if h.state == name then return end
    local old = h.state
    h.state = name
    fire(sig(D(hu), 'StateChanged'), Enum.HumanoidStateType[old], Enum.HumanoidStateType[name])
end
function X.setHealth(hu, n)
    local h = humans[hu] or {}
    local was = get(hu, 'Health')
    if was <= 0 and h.dead then return end
    n = math.clamp(n, 0, get(hu, 'MaxHealth'))
    if n == was then return end
    put(hu, 'Health', n)
    fire(sig(D(hu), 'HealthChanged'), n)
    if n <= 0 and humans[hu] and not h.dead and not (D(hu).states and D(hu).states.Dead == false) then
        h.dead = true
        enterState(hu, 'Dead')
        fire(sig(D(hu), 'Died'))
    end
end
function X.jumpSpeed(hu)
    if get(hu, 'UseJumpPower') then return get(hu, 'JumpPower') end
    return math.sqrt(2 * get(workspace, 'Gravity') * get(hu, 'JumpHeight'))
end
function X.leap(hu)
    local h = humans[hu]
    if not h or h.dead or not h.ground or X.jumpSpeed(hu) <= 0 or h.seat then return end
    h.v = v3(h.v.X, X.jumpSpeed(hu), h.v.Z)
    h.ground = nil
    fire(sig(D(hu), 'Jumping'), true)
    enterState(hu, 'Jumping')
end
function X.unseat(hu)
    local h = humans[hu]
    if h and h.seat then
        local seat = h.seat
        h.seat, h.left = nil, now
        put(seat, 'Occupant', nil)
        put(hu, 'Sit', false)
        put(hu, 'SeatPart', nil)
        h.v = v3(0, 30, 0)
        fire(sig(D(hu), 'Seated'), false)
    end
end
function X.seatOn(hu, seat)
    local h = humans[hu]
    if not h or h.dead or h.seat or get(seat, 'Occupant') or get(seat, 'Disabled') then return end
    h.seat = seat
    put(seat, 'Occupant', hu)
    put(hu, 'Sit', true)
    put(hu, 'SeatPart', seat)
    fire(sig(D(hu), 'Seated'), true, seat)
    enterState(hu, 'Seated')
end
METHODS.Seat = {Sit = function(x, hu) X.seatOn(hu, x) end}
METHODS.VehicleSeat = METHODS.Seat
function X.equip(hu, tool)
    local model = D(hu).parent
    for _, t in table.clone(D(model).children) do if D(t).class == 'Tool' and t ~= tool then METHODS.Humanoid.UnequipTools(hu) end end
    if tool and D(tool).parent ~= model then
        setParent(tool, model)
        local handle = find(tool, function(d) return d.props.Name == 'Handle' end)
        local hand = find(model, function(d) return d.props.Name == 'RightHand' or d.props.Name == 'Right Arm' end)
        if get(tool, 'RequiresHandle') and not handle then
            note(`{path(tool)} has RequiresHandle but no part called Handle, so it can't be held`)
        elseif handle and hand then
            if get(handle, 'Anchored') then note(`The Handle of {D(tool).props.Name} is anchored, so the player would be stuck`) end
            carry(handle, product(product(frameOf(hand), CF.new(0, -.5, 0)), inverse(get(tool, 'Grip'))))
            local weld = new('Weld', 'RightGrip')
            D(weld).props.C0 = product(inverse(frameOf(hand)), frameOf(handle))
            D(weld).props.Part0, D(weld).props.Part1 = hand, handle
            setParent(weld, hand)
        end
        fire(sig(D(tool), 'Equipped'), nil)
    end
end
METHODS.Humanoid = {
    TakeDamage = function(hu, n)
        num(n, 1, 'TakeDamage')
        if D(hu).parent and find(D(hu).parent, function(d) return d.class == 'ForceField' end) then return end
        X.setHealth(hu, get(hu, 'Health') - n)
    end,
    MoveTo = function(hu, p, part)
        local h = humans[hu]
        if not h then return end
        h.to, h.toPart, h.since = needV(p, 1, 'MoveTo'), part, now
        local root = find(D(hu).parent, function(d) return d.props.Name == 'HumanoidRootPart' end)
        if not root or get(root, 'Anchored') then note(`{path(hu)}:MoveTo does nothing: the model needs a HumanoidRootPart that is not anchored`) end
    end,
    Move = function(hu, way) if humans[hu] then humans[hu].way = if way.Magnitude > .01 then way.Unit else nil end end,
    EquipTool = function(hu, tool)
        local was = ctx
        ctx = SERVER
        X.equip(hu, tool)
        ctx = was
    end,
    UnequipTools = function(hu)
        local player = players:GetPlayerFromCharacter(D(hu).parent)
        for _, t in table.clone(D(D(hu).parent).children) do
            if D(t).class == 'Tool' then
                each(D(hu).parent, function(w) if D(w).props.Name == 'RightGrip' then setParent(w, nil) end end)
                fire(sig(D(t), 'Unequipped'))
                setParent(t, player and D(player).bag)
            end
        end
    end,
    ChangeState = function(hu, state)
        local name = state.Name
        if name == 'Jumping' and humans[hu] then
            humans[hu].ground = humans[hu].ground or true
            X.leap(hu)
        elseif name == 'Dead' then X.setHealth(hu, 0)
        elseif humans[hu] then enterState(hu, name) end
    end,
    GetState = function(hu) return Enum.HumanoidStateType[if humans[hu] then humans[hu].state else 'None'] end,
    SetStateEnabled = function(hu, state, on) D(hu).states = D(hu).states or {} D(hu).states[state.Name] = on end,
    GetStateEnabled = function(hu, state) return not (D(hu).states and D(hu).states[state.Name] == false) end,
    GetAppliedDescription = function() fail("Avatars can't be read here", 2) end,
}
GET.Humanoid = {
    MoveDirection = function(hu) return if humans[hu] then humans[hu].going or v3(0, 0, 0) else v3(0, 0, 0) end,
    FloorMaterial = function(hu) local h = humans[hu] return if h and luaType(h.ground) == 'table' then get(h.ground, 'Material') else Enum.Material.Air end,
    RootPart = function(hu) return D(hu).parent and find(D(hu).parent, function(d) return d.props.Name == 'HumanoidRootPart' end) end,
}
SET.Humanoid = {
    Health = function(hu, n) X.setHealth(hu, n) end,
    MaxHealth = function(hu, n) put(hu, 'MaxHealth', n) if get(hu, 'Health') > n then X.setHealth(hu, n) end end,
    Jump = function(hu, on) if on then X.leap(hu) end end,
    Sit = function(hu, on) if not on then X.unseat(hu) end end,
}
METHODS.Animator = {LoadAnimation = function() fail("Animations need an uploaded asset, so they can't be used here. Move the parts with TweenService", 2) end}
METHODS.Tool = {
    Activate = function(x) if get(x, 'Enabled') then fire(sig(D(x), 'Activated')) end end,
    Deactivate = function(x) fire(sig(D(x), 'Deactivated')) end,
}

local touching = {}
local function touch(a, b)                      -- a is in the hands of the physics
    if not get(a, 'CanTouch') or not get(b, 'CanTouch') then return end
    fire(sig(D(a), 'Touched'), b)
    fire(sig(D(b), 'Touched'), a)
end
function X.limbs(model)
    local all = {}
    for _, c in D(model).children do if isA(D(c), 'BasePart') then table.insert(all, c) end end
    return all
end
X.LOW = {LeftFoot = 1, RightFoot = 2, HumanoidRootPart = 3, UpperTorso = 4, Head = 5, ['Left Leg'] = 1, ['Right Leg'] = 2, Torso = 4}

function X.stepHuman(hu, h, dt)
    local model = D(hu).parent
    local root = model and find(model, function(d) return d.props.Name == 'HumanoidRootPart' end)
    if not root or not inGame(D(model)) or not under(D(model), workspace) then return end
    if get(root, 'Anchored') then h.v = v3(0, 0, 0) return end
    local b = bodies[root]
    if b and b.kick then                        -- a script threw it
        h.v, b.kick = b.v, false
        if h.v.Y > 1 then h.ground = nil if h.state ~= 'Jumping' then enterState(hu, 'Freefall') end end
    end
    if not h.foot then
        local low = bounds(model)
        h.foot = math.max(frameOf(root)[2] - low.Y, .5)
    end
    local at = frameOf(root)
    local pos = at.Position
    if h.seat then
        local seat = h.seat
        if h.jump then h.jump = nil X.unseat(hu) return end
        if not inGame(D(seat)) then X.unseat(hu) return end
        local want = product(frameOf(seat), CF.new(0, sizeOf(seat).Y / 2 + 1.5, 0))
        model:PivotTo(want)
        h.v = v3(0, 0, 0)
        return
    end
    if h.dead then return end
    local held = {model}
    -- where to
    local way = h.way or h.keys
    if h.to then
        local goal = if h.toPart then toWorld(frameOf(h.toPart), h.to) else h.to
        local flat = v3(goal.X - pos.X, 0, goal.Z - pos.Z)
        if flat.Magnitude < 1 or now - h.since > 8 then
            h.to = nil
            fire(sig(D(hu), 'MoveToFinished'), flat.Magnitude < 1)
        else
            way = flat.Unit
        end
    end
    local speed = if D(hu).props.PlatformStand then 0 else get(hu, 'WalkSpeed')
    h.going = way or v3(0, 0, 0)
    local want = if way then way * speed else v3(0, 0, 0)
    local grip = math.min(1, dt * (if h.ground then 14 else 4))
    if h.drive then want = v3(0, 0, 0) end
    local vx, vz = h.v.X + (want.X - h.v.X) * grip, h.v.Z + (want.Z - h.v.Z) * grip
    local vy = h.v.Y - (if h.ground then 0 else get(workspace, 'Gravity') * dt)
    if h.drive then vx, vy, vz = h.drive.X or vx, h.drive.Y or vy, h.drive.Z or vz if vy > .5 then h.ground = nil end end
    if h.jump then h.jump = nil h.v = v3(vx, vy, vz) X.leap(hu) vy = h.v.Y end
    local function solid(p) return get(p, 'CanCollide') and not shut(held, p) end
    local belt = v3(0, 0, 0)
    if luaType(h.ground) == 'table' and get(h.ground, 'Anchored') then belt = get(h.ground, 'AssemblyLinearVelocity') end
    -- sideways, against what is higher than a step
    local go = v3((vx + belt.X) * dt, 0, (vz + belt.Z) * dt)
    if go.Magnitude > 1e-6 then
        local reach = go + go.Unit * .6
        for _, up in {-h.foot + 1.3, 0, 1.4} do
            local t, wall, n = cast(pos + v3(0, up, 0), reach, solid)
            if t and n.Y < .7 then
                if way and D(wall).class == 'TrussPart' then vy, h.ground, h.v = 11, nil, v3(vx, 11, vz) end      -- a truss is climbed by walking against it
                local into = -go:Dot(n)           -- as far as the wall, and along it
                if into > 0 then go += n * (into - math.min(into, math.max(0, reach.Magnitude * t - .6) * into / go.Magnitude)) end
                h.wall = now
                if go.Magnitude < 1e-6 then break end
                reach = go + go.Unit * .6
            end
        end
        pos += go
    end
    -- up and down: the feet, and four points around them
    local feet = pos.Y - h.foot
    local top, floor
    for _, o in {v3(0, 0, 0), v3(.8, 0, 0), v3(-.8, 0, 0), v3(0, 0, .8), v3(0, 0, -.8)} do
        local from = v3(pos.X + o.X, feet + 1.3, pos.Z + o.Z)
        local down = 1.3 + math.max(0, -vy * dt) + (if h.ground then .35 else .02)
        local t, hit, n = cast(from, v3(0, -down, 0), solid)
        if t and n.Y > .3 then
            local y = from.Y - down * t
            if not top or y > top + .01 then top, floor = y, hit end
        end
    end
    if floor and vy <= .01 then
        if not h.ground then
            fire(sig(D(hu), 'FreeFalling'), false)
            enterState(hu, 'Landed')
            enterState(hu, 'Running')
            if model == h.of and h.player then h.landed = now end
        end
        h.ground = floor
        pos = v3(pos.X, top + h.foot, pos.Z)
        vy = 0
        if way and isA(D(floor), 'Seat') then X.seatOn(hu, floor) end
        if (isA(D(floor), 'Seat') or isA(D(floor), 'VehicleSeat')) and now - (h.left or -9) > 3 then X.seatOn(hu, floor) end
    else
        if h.ground and h.ground ~= true then fire(sig(D(hu), 'FreeFalling'), true) end
        if vy > 0 then
            local t = cast(pos + v3(0, 1.5, 0), v3(0, vy * dt + .6, 0), solid)
            if t then vy = 0 end
        end
        h.ground = nil
        if vy < 0 and h.state ~= 'Freefall' then enterState(hu, 'Freefall') end
        pos += v3(0, vy * dt, 0)
    end
    h.v = v3(vx, vy, vz)
    bodies[root] = bodies[root] or {w = v3(0, 0, 0)}
    bodies[root].v = v3(vx, vy, vz)
    local turned = at
    if way and get(hu, 'AutoRotate') then turned = look(v3(0, 0, 0), way) end
    local fresh = moved(turned, pos)
    if fresh ~= at then
        local by = product(fresh, inverse(at))
        for _, p in joined(root) do place(p, product(by, frameOf(p))) end
        for _, p in X.limbs(model) do if not joints[p] then place(p, product(by, frameOf(p))) end end
    end
    if go.Magnitude > 1e-4 then h.walked = (h.walked or 0) + go.Magnitude end
    if pos.Y < get(workspace, 'FallenPartsDestroyHeight') then X.setHealth(hu, 0) end
end

function X.touchHuman(hu, h)
    local model = D(hu).parent
    if not model or h.dead or not under(D(model), workspace) then return end
    local root = find(model, function(d) return d.props.Name == 'HumanoidRootPart' end)
    if not root then return end
    local low = h.foot or 3
    local c = frameOf(root)
    local box, half = product(c, CF.new(0, (5.1 - low) - 2.6 + .05, 0)), v3(1.05, 2.65, .65)
    if h.half then half = h.half end
    local seen = {}
    h.touch = h.touch or {}
    local was = h.touch
    for _, p in refresh() do
        if not under(D(p), model) and overlap(box, half, frameOf(p), sizeOf(p) / 2) then
            local again = was[p]
            local stride = math.floor((h.walked or 0) / 3)
            if not again or again[2] ~= stride then      -- each step touches the floor again
                local y = toLocal(frameOf(root), METHODS.BasePart.GetClosestPointOnSurface(p, c.Position)).Y
                local limb
                for _, l in X.limbs(model) do
                    local rank = X.LOW[D(l).props.Name]
                    if rank and (if y < -low + 1 then rank == 1 + stride % 2 elseif y > 1 then rank == 5 elseif y > -.5 then rank == 4 else rank == 3) then limb = l break end
                end
                limb = limb or root
                again = {again and again[1] or limb, stride}
                touch(limb, p)
                local tool = D(p).parent             -- a tool that lies about is in his hand when he walks over its Handle
                if h.player and tool and D(tool).class == 'Tool' and D(p).props.Name == 'Handle' and not humanOf(D(tool).parent) then METHODS.Humanoid.EquipTool(hu, tool) end
            end
            seen[p] = again
        end
    end
    for p, had in was do
        if not seen[p] and inGame(D(p)) then
            fire(sig(D(p), 'TouchEnded'), had[1])
            fire(sig(D(had[1]), 'TouchEnded'), p)
        end
    end
    h.touch = seen
end

-- What is loose falls, rests and rolls to a stop. A box each, the assembly moves with its root.
function X.stepLoose(dt)
    local done = {}
    for _, x in table.clone(refresh()) do
        if not get(x, 'Anchored') and not done[x] and D(x).parent then
            local root, all = rootOf(x)
            for _, p in all do done[p] = true end
            local owner = D(root).parent and humanOf(D(root).parent)
            if not get(root, 'Anchored') and not (owner and humans[owner]) then
                local b = bodies[root] or {v = v3(0, 0, 0), w = v3(0, 0, 0)}
                bodies[root] = b
                local v = b.drive or b.v - (if b.rest then v3(0, 0, 0) else v3(0, get(workspace, 'Gravity') * dt * (1 - (b.lift or 0)), 0))
                b.kick = false
                local skip = {}
                for _, p in all do skip[p] = true end
                local function solid(p) return not skip[p] and get(p, 'CanCollide') and not (D(p).parent and humanOf(D(p).parent)) end
                local c, half = frameOf(root), sizeOf(root) / 2
                local low, high = c[2], c[2]
                for _, p in all do
                    if get(p, 'CanCollide') then
                        for _, k in X.corners(frameOf(p), sizeOf(p) / 2) do low, high = math.min(low, k.Y), math.max(high, k.Y) end
                    end
                end
                local go = v * dt
                local flat = v3(go.X, 0, go.Z)
                if flat.Magnitude > 1e-5 then
                    local t, _, n = cast(c.Position, flat + flat.Unit * math.min(half.X, half.Z), solid)
                    if t and n.Y < .7 then
                        go -= n * math.min(0, flat:Dot(n))
                        v -= n * math.min(0, v:Dot(n))
                    end
                end
                local drop = c[2] - low
                local collides = get(root, 'CanCollide')
                local t, floor = nil, nil
                if collides then t, floor = cast(c.Position + go * v3(1, 0, 1), v3(0, -(drop + math.max(0, -go.Y) + .05), 0), solid) end
                if t and v.Y <= .01 then
                    local y = c[2] - (drop + math.max(0, -go.Y) + .05) * t
                    go = v3(go.X, y + drop - c[2], go.Z)
                    local spring = get(root, 'CustomPhysicalProperties')
                    local bounce = if spring then spring.Elasticity else 0
                    local rub = if D(root).props.Shape and D(root).props.Shape.Name == 'Ball' then .3 else 4
                    v = v3(v.X * math.max(0, 1 - rub * dt), if v.Y < -6 then -v.Y * bounce else 0, v.Z * math.max(0, 1 - rub * dt))
                    if get(floor, 'Anchored') then
                        local belt = get(floor, 'AssemblyLinearVelocity')
                        if belt.Magnitude > 0 then v = v3(belt.X, v.Y, belt.Z) end
                    end
                    b.rest = v.Magnitude < .1
                else
                    b.rest = false
                end
                if b.rest and floor and not get(floor, 'Anchored') then b.rest = false end
                if b.rest and frame % 10 == 0 and collides and not cast(c.Position, v3(0, -(drop + .3), 0), solid) then b.rest = false end
                b.v = v
                if go.Magnitude > 1e-6 or b.w.Magnitude > 1e-3 then
                    local spin = if b.w.Magnitude > 1e-3 then axisAngle(b.w, b.w.Magnitude * dt) else nil
                    local fresh = if spin then moved(product(spin, moved(c, v3(0, 0, 0))), c.Position + go) else moved(c, c.Position + go)
                    if not b.spin then b.w *= math.max(0, 1 - 2 * dt) end
                    carry(root, fresh)
                end
                for _, p in all do
                    local pd = D(p)
                    pd.touch = pd.touch or {}
                    local at, size, seen = frameOf(p), sizeOf(p) / 2 + v3(.05, .05, .05), {}
                    if #sig(pd, 'Touched').list > 0 or go.Magnitude > .01 or frame % 6 == 0 then
                        for _, o in refresh() do
                            if not skip[o] and overlap(at, size, frameOf(o), sizeOf(o) / 2) then
                                seen[o] = true
                                if not pd.touch[o] and not (D(o).parent and humanOf(D(o).parent)) then touch(p, o) end
                            end
                        end
                        for o in pd.touch do if not seen[o] and inGame(D(o)) then fire(sig(pd, 'TouchEnded'), o) fire(sig(D(o), 'TouchEnded'), p) end end
                        pd.touch = seen
                    end
                end
                if frameOf(root)[2] < get(workspace, 'FallenPartsDestroyHeight') then
                    for _, p in all do destroy(p) end
                end
            end
        end
    end
end

-- The few constraints that push something along
function X.drives()
    for _, b in bodies do b.drive, b.spin, b.lift = nil, nil, nil end
    for _, h in humans do h.drive = nil end
    each(workspace, function(x)
        local d = D(x)
        if not isA(d, 'Constraint') or d.class == 'WeldConstraint' or not get(x, 'Enabled') then return end
        local a = get(x, 'Attachment0')
        local part = a and D(a).parent
        if not part or not isA(D(part), 'BasePart') then return end
        local b, root = bodyOf(part)
        local hu = D(root).parent and humanOf(D(root).parent)
        local goal
        if d.class == 'LinearVelocity' then
            goal = get(x, 'VectorVelocity')
            if get(x, 'RelativeTo').Name == 'Attachment0' then goal = rotate(frameOf(part), goal) end
        elseif d.class == 'AlignPosition' then
            local other = get(x, 'Attachment1')
            local to = if other then toWorld(frameOf(D(other).parent), get(other, 'CFrame').Position) else get(x, 'Position')
            goal = (to - frameOf(part).Position) * math.clamp(get(x, 'Responsiveness') / 2, 1, 20)
            local cap = get(x, 'MaxVelocity')
            if cap > 0 and goal.Magnitude > cap then goal = goal.Unit * cap end
        elseif d.class == 'AngularVelocity' then b.w, b.spin = get(x, 'AngularVelocity'), true
        elseif d.class == 'VectorForce' then
            local mass = if hu then 13.6 else part:GetMass()
            local force = get(x, 'Force')
            if hu then humans[hu].v += force / mass * STEP else b.v += force / mass * STEP end
        end
        if goal then if hu and humans[hu] then humans[hu].drive = goal else b.drive = goal b.v = goal b.rest = false end end
    end)
end

---------------------------------------------------------------------------------------------- services
function X.service(name, class)
    local x = new(class or name, name)
    if name ~= 'Players' then D(x).children = {} end
    services[name] = x
    return x
end
API.classes.DataModel = {props = {PlaceId = {'P', 'int64', '0', true}, GameId = {'P', 'int64', '0', true}, JobId = {'P', 'string', '', true}, Workspace = {'C', 'Workspace', nil, true}}, calls = {}, events = {}, old = {}, up = 'Instance'}
game = new('DataModel', 'Game')
for _, name in {'Workspace', 'Players', 'Lighting', 'ReplicatedFirst', 'ReplicatedStorage', 'ServerScriptService', 'ServerStorage', 'StarterGui', 'StarterPack', 'StarterPlayer', 'Teams', 'SoundService', 'TextChatService',
    'RunService', 'TweenService', 'UserInputService', 'ContextActionService', 'CollectionService', 'Debris', 'PathfindingService', 'ProximityPromptService', 'GuiService'} do
    setParent(X.service(name), game)
end
workspace, players = services.Workspace, services.Players
D(game).props.Workspace = workspace
for _, name in {'StarterPlayerScripts', 'StarterCharacterScripts'} do setParent(new(name), services.StarterPlayer) end
for _, name in {'BubbleChatConfiguration', 'ChatWindowConfiguration'} do setParent(new(name), services.TextChatService) end
local camera = new('Camera')
setParent(camera, workspace)
D(workspace).props.CurrentCamera = camera
METHODS.DataModel = {
    GetService = function(_, name) return services[name] or fail(`'{tostring(name)}' is not a X.service that a build may use`, 2) end,
    BindToClose = function() end, IsLoaded = function() return true end,
}
METHODS.DataModel.FindService = METHODS.DataModel.GetService
METHODS.RunService = {
    IsServer = function() return ctx.side == 'server' end, IsClient = function() return ctx.side == 'client' end, IsStudio = function() return true end, IsRunning = function() return running end,
    IsRunMode = function() return false end, IsEdit = function() return not running end,
    BindToRenderStep = function(x, name, rank, fn)
        if ctx.side ~= 'client' then fail('BindToRenderStep only works in a LocalScript', 2) end
        D(x).bound = D(x).bound or {}
        table.insert(D(x).bound, {name = name, rank = rank, fn = fn, ctx = ctx})
        table.sort(D(x).bound, function(a, b) return a.rank < b.rank end)
    end,
    UnbindFromRenderStep = function(x, name) for i, b in D(x).bound or {} do if b.name == name then table.remove(D(x).bound, i) break end end end,
}
METHODS.CollectionService = {
    GetTagged = function(_, t) local all = {} each(game, function(x) if D(x).tags[t] and not hidden(D(x)) then table.insert(all, x) end end) return all end,
    GetInstanceAddedSignal = function(_, t) tags[t] = tags[t] or {added = signal(t), removed = signal(t)} return tags[t].added end,
    GetInstanceRemovedSignal = function(_, t) tags[t] = tags[t] or {added = signal(t), removed = signal(t)} return tags[t].removed end,
    AddTag = function(_, x, t) x:AddTag(t) end, RemoveTag = function(_, x, t) x:RemoveTag(t) end, HasTag = function(_, x, t) return x:HasTag(t) end, GetTags = function(_, x) return x:GetTags() end,
}
METHODS.Debris = {AddItem = function(_, x, t) task.delay(t or 10, function() destroy(x) end) end}

function X.curve(style, t)
    if style == 'Linear' then return t elseif style == 'Sine' then return 1 - math.cos(t * math.pi / 2) elseif style == 'Quad' then return t * t
    elseif style == 'Cubic' then return t ^ 3 elseif style == 'Quart' then return t ^ 4 elseif style == 'Quint' then return t ^ 5
    elseif style == 'Exponential' then return if t == 0 then 0 else 2 ^ (10 * t - 10) elseif style == 'Circular' then return 1 - math.sqrt(1 - t * t)
    elseif style == 'Back' then return 2.70158 * t ^ 3 - 1.70158 * t * t
    elseif style == 'Elastic' then return if t == 0 or t == 1 then t else -(2 ^ (10 * t - 10)) * math.sin((t * 10 - 10.75) * 2 * math.pi / 3) end
    local u = 1 - t                             -- Bounce
    local b = if u < 1 / 2.75 then 7.5625 * u * u elseif u < 2 / 2.75 then 7.5625 * (u - 1.5 / 2.75) ^ 2 + .75 elseif u < 2.5 / 2.75 then 7.5625 * (u - 2.25 / 2.75) ^ 2 + .9375 else 7.5625 * (u - 2.625 / 2.75) ^ 2 + .984375
    return 1 - b
end
function X.ease(info, t)
    local style, way = info.EasingStyle.Name, info.EasingDirection.Name
    if way == 'In' then return X.curve(style, t) elseif way == 'Out' then return 1 - X.curve(style, 1 - t) end
    return if t < .5 then X.curve(style, t * 2) / 2 else 1 - X.curve(style, 2 - t * 2) / 2
end
function X.blend(a, b, t)
    local k = typeOf(a)
    if k == 'number' then return a + (b - a) * t elseif k == 'boolean' or k == 'EnumItem' then return if t >= 1 then b else a end
    if k == 'UDim' then return ud(a.Scale + (b.Scale - a.Scale) * t, a.Offset + (b.Offset - a.Offset) * t) end
    if k == 'NumberRange' then return env.NumberRange.new(a.Min + (b.Min - a.Min) * t, a.Max + (b.Max - a.Max) * t) end
    return a:Lerp(b, t)
end
X.tweens = {}
METHODS.TweenService = {
    Create = function(_, x, info, goals)
        if typeOf(x) ~= 'Instance' then fail('Unable to cast value to Object: TweenService:Create needs an instance, got ' .. typeOf(x), 2) end
        if typeOf(info) ~= 'TweenInfo' then fail('TweenService:Create needs a TweenInfo as its second argument', 2) end
        local d = D(x)
        for k, v in goals do
            local p = member(d.class, 'props', k)
            if not p then fail(`TweenService:Create no property named '{k}' for object '{d.props.Name}'`, 2) end
            local have = x[k]
            if not table.find({'number', 'boolean', 'CFrame', 'Rect', 'Color3', 'UDim', 'UDim2', 'Vector2', 'Vector3', 'EnumItem'}, typeOf(have)) then
                fail(`TweenService:Create property named '{k}' cannot be tweened due to type mismatch`, 2)
            end
            if typeOf(v) ~= typeOf(have) then fail(`TweenService:Create property named '{k}' on object '{d.props.Name}' is a {typeOf(have)}, got {typeOf(v)}`, 2) end
        end
        local t = new('Tween')
        D(t).props.Instance = x
        D(t).run = {x = x, info = info, goals = goals, ctx = ctx, at = 0}
        return t
    end,
    GetValue = function(_, t, style, way) return X.ease({EasingStyle = style, EasingDirection = way}, math.clamp(t, 0, 1)) end,
}
function X.endTween(t, state)
    D(t).props.PlaybackState = Enum.PlaybackState[state]
    fire(sig(D(t), 'Completed'), Enum.PlaybackState[state])
end
METHODS.TweenBase = {
    Play = function(t)
        local r = D(t).run
        for other, o in X.tweens do               -- the newest one wins, as in Roblox
            if o ~= r and o.x == r.x then
                local clash = false
                for k in o.goals do if r.goals[k] ~= nil then clash = true end end
                if clash then X.tweens[other] = nil X.endTween(other, 'Cancelled') end
            end
        end
        if not r.paused then r.at, r.from = 0, nil end
        r.paused = false
        D(t).props.PlaybackState = Enum.PlaybackState.Playing
        X.tweens[t] = r
    end,
    Cancel = function(t) if X.tweens[t] then X.tweens[t] = nil X.endTween(t, 'Cancelled') end end,
    Pause = function(t) if X.tweens[t] then X.tweens[t].paused = true X.tweens[t] = nil D(t).props.PlaybackState = Enum.PlaybackState.Paused end end,
}
function X.stepTweens(dt)
    for t, r in table.clone(X.tweens) do
        if X.tweens[t] == r then
            r.at += dt
            local before = ctx
            ctx = {side = r.ctx.side, name = r.ctx.name, mute = r.ctx.mute}
            local at = r.at - r.info.DelayTime
            if D(r.x).locked then X.tweens[t] = nil
            elseif at >= 0 then
                if not r.from then
                    r.from = {}
                    for k in r.goals do r.from[k] = r.x[k] end
                end
                local long = math.max(r.info.Time, 1e-4)
                local whole = if r.info.Reverses then 2 * long else long
                local round = math.floor(at / whole + 1e-9)
                local over = r.info.RepeatCount >= 0 and round > r.info.RepeatCount
                local p = if over then (if r.info.Reverses then 0 else 1) else (at - round * whole) / long
                if p > 1 then p = 2 - p end
                p = if p >= 1 then 1 elseif p <= 0 then 0 else X.ease(r.info, p)
                local ok, why = pcall(function() for k, goal in r.goals do r.x[k] = X.blend(r.from[k], goal, p) end end)
                if not ok then note(why) X.tweens[t] = nil end
                if over then X.tweens[t] = nil X.endTween(t, 'Completed') end
            end
            ctx = before
        end
    end
end

METHODS.Sound = {
    Play = function(x)
        local d = D(x)
        if not d.near and ctx.side == 'client' and not mine(d) then d.seen = d.seen or {} end
        d.played, d.playing, d.count = now, true, (d.count or 0) + 1
        fire(sig(d, 'Played'), get(x, 'SoundId'))
    end,
    Stop = function(x) D(x).playing = false end, Pause = function(x) D(x).playing = false end, Resume = function(x) D(x).playing, D(x).played = true, now end,
}
function X.sounding(x) local d = D(x) return get(x, 'SoundId') ~= '' and inGame(d) and (d.playing or false) and (get(x, 'Looped') or now - d.played < 1.5) end
GET.Sound = {IsPlaying = X.sounding, Playing = X.sounding, TimeLength = function() return 1 end, IsLoaded = function() return true end, TimePosition = function(x) return if D(x).played then now - D(x).played else 0 end}
SET.Sound = {Playing = function(x, on) if on then x:Play() else x:Stop() end put(x, 'Playing', on) end}
METHODS.SoundService = {PlayLocalSound = function(_, x) x:Play() end}
METHODS.ParticleEmitter = {Emit = function(x, n) D(x).burst, D(x).puffs = now, (D(x).puffs or 0) + (n or 16) end, Clear = function() end}
METHODS.Explosion = {}
METHODS.PathfindingService = {CreatePath = function() local p = new('Path') return p end}
METHODS.Path = {
    ComputeAsync = function(x, a, b) needV(a, 1, 'ComputeAsync') needV(b, 2, 'ComputeAsync') pause(0) D(x).way = {a, b} D(x).props.Status = Enum.PathStatus.Success end,
    GetWaypoints = function(x)
        local all, w = {}, D(x).way
        if w then
            local n = math.max(1, math.ceil((w[2] - w[1]).Magnitude / 4))
            for i = 0, n do table.insert(all, {Position = w[1]:Lerp(w[2], i / n), Action = Enum.PathWaypointAction.Walk, Label = ''}) end
        end
        return all
    end,
}
METHODS.Lighting = {
    GetMinutesAfterMidnight = function(x) return get(x, 'ClockTime') * 60 end, SetMinutesAfterMidnight = function(x, n) x.ClockTime = (n / 60) % 24 end,
    GetSunDirection = function(x) local a = (get(x, 'ClockTime') - 6) / 12 * math.pi return v3(math.cos(a), math.sin(a), 0) end,
    GetMoonDirection = function(x) return -x:GetSunDirection() end,
}
GET.Lighting = {TimeOfDay = function(x) local t = get(x, 'ClockTime') return string.format('%02d:%02d:%02d', math.floor(t), math.floor(t * 60) % 60, math.floor(t * 3600) % 60) end}
SET.Lighting = {
    ClockTime = function(x, n) put(x, 'ClockTime', n % 24) end,
    TimeOfDay = function(x, t) local h, m = t:match('(%d+):(%d+)') put(x, 'ClockTime', (tonumber(h) or 0) + (tonumber(m) or 0) / 60) if not running then D(x).set.TimeOfDay, D(x).set.ClockTime = nil, true end end,
}
METHODS.Teams = {GetTeams = function(x) return visible(D(x).children) end}
METHODS.Team = {GetPlayers = function(t) local all = {} for _, p in players:GetPlayers() do if get(p, 'Team') == t then table.insert(all, p) end end return all end}
METHODS.StarterGui = {SetCore = function() end, SetCoreGuiEnabled = function() end, GetCoreGuiEnabled = function() return true end}
METHODS.GuiService = {GetGuiInset = function() return v2(0, 58), v2(0, 0) end, IsTenFootInterface = function() return false end}
METHODS.Camera = {
    WorldToViewportPoint = function(x, p)
        local l = toLocal(get(x, 'CFrame'), p)
        local f = 360 / math.tan(math.rad(get(x, 'FieldOfView')) / 2)
        return v3(640 + l.X / math.max(-l.Z, .01) * f, 360 - l.Y / math.max(-l.Z, .01) * f, -l.Z), l.Z < 0
    end,
    ViewportPointToRay = function(x, sx, sy)
        local c = get(x, 'CFrame')
        local f = 360 / math.tan(math.rad(get(x, 'FieldOfView')) / 2)
        return X.RayOf({Origin = c.Position, Direction = rotate(c, v3((sx - 640) / f, (360 - sy) / f, -1).Unit), Unit = false})
    end,
}
METHODS.Camera.WorldToScreenPoint, METHODS.Camera.ScreenPointToRay = METHODS.Camera.WorldToViewportPoint, METHODS.Camera.ViewportPointToRay

-- Between the two sides
function X.plainCopy(v, seen)
    if typeOf(v) == 'function' or typeOf(v) == 'thread' then return nil end
    if typeOf(v) == 'Instance' and D(v).near then return nil end
    if typeOf(v) ~= 'table' then return v end
    local t = {}
    for k, x in v do t[k] = X.plainCopy(x) end
    return t
end
function X.packed(...)
    local a = table.pack(...)
    for i = 1, a.n do a[i] = X.plainCopy(a[i]) end
    return a
end
local function need(side, call)
    if ctx.side ~= side then fail(`{call} can only be called from {if side == 'client' then 'a LocalScript' else 'a server Script'}`, 3) end
end
function X.isPlayer(p, call) if typeOf(p) ~= 'Instance' or D(p).class ~= 'Player' then fail(`{call}: the first argument has to be the player, got {typeOf(p)}`, 3) end end
X.remote = {
    FireServer = function(x, ...) need('client', 'FireServer') local a = X.packed(...) fire(sig(D(x), 'OnServerEvent'), me, table.unpack(a, 1, a.n)) end,
    FireClient = function(x, p, ...) need('server', 'FireClient') X.isPlayer(p, 'FireClient') if p == me then local a = X.packed(...) fire(sig(D(x), 'OnClientEvent'), table.unpack(a, 1, a.n)) end end,
    FireAllClients = function(x, ...) need('server', 'FireAllClients') local a = X.packed(...) fire(sig(D(x), 'OnClientEvent'), table.unpack(a, 1, a.n)) end,
}
METHODS.RemoteEvent, METHODS.UnreliableRemoteEvent, METHODS.BaseRemoteEvent = X.remote, X.remote, X.remote
function X.invoke(x, name, ...)
    local since = now
    while not D(x).props[name] do
        if now - since > 5 then fail(`{path(x)}.{name} was never set, so the call waits forever`, 3) end
        pause(0)
    end
    local fn, where = table.unpack(D(x).props[name])
    local args, result = table.pack(...), nil
    local before = ctx
    ctx = where
    start(function() result = table.pack(fn(table.unpack(args, 1, args.n))) end)
    ctx = before
    while not result do
        if now - since > 20 then fail(`{path(x)}.{name} gave no answer`, 3) end
        pause(0)
    end
    return table.unpack(result, 1, result.n)
end
METHODS.RemoteFunction = {
    InvokeServer = function(x, ...) need('client', 'InvokeServer') local a = X.packed(...) return X.invoke(x, 'OnServerInvoke', me, table.unpack(a, 1, a.n)) end,
    InvokeClient = function(x, p, ...) need('server', 'InvokeClient') X.isPlayer(p, 'InvokeClient') return X.invoke(x, 'OnClientInvoke', ...) end,
}
METHODS.BindableEvent = {Fire = function(x, ...) fire(sig(D(x), 'Event'), ...) end}
METHODS.BindableFunction = {Invoke = function(x, ...) return X.invoke(x, 'OnInvoke', ...) end}

-- His keys and mouse
local keys = {}
METHODS.UserInputService = {
    IsKeyDown = function(_, k) return keys[k.Name] == true end, GetKeysPressed = function() return {} end, IsMouseButtonPressed = function(_, b) return keys[b.Name] == true end,
    GetMouseLocation = function() return v2(640, 360) end, GetFocusedTextBox = function() return nil end, GetLastInputType = function() return Enum.UserInputType.Keyboard end,
    GetMouseDelta = function() return v2(0, 0) end,
}
D(services.UserInputService).props.KeyboardEnabled, D(services.UserInputService).props.MouseEnabled = true, true
METHODS.ContextActionService = {
    BindAction = function(x, name, fn, _, ...) D(x).acts = D(x).acts or {} D(x).acts[name] = {fn = fn, keys = {...}, ctx = ctx} end,
    BindActionAtPriority = function(x, name, fn, _, _, ...) D(x).acts = D(x).acts or {} D(x).acts[name] = {fn = fn, keys = {...}, ctx = ctx} end,
    UnbindAction = function(x, name) if D(x).acts then D(x).acts[name] = nil end end,
    SetTitle = function() end, SetPosition = function() end, SetImage = function() end, SetDescription = function() end, GetButton = function() return nil end,
}
local function key(name, down)
    if (keys[name] or false) == down then return end
    keys[name] = down
    local mouse = name:sub(1, 5) == 'Mouse'
    local input = new('InputObject')
    if not mouse then D(input).props.KeyCode = Enum.KeyCode[name] end
    D(input).props.UserInputType = if mouse then Enum.UserInputType[name] else Enum.UserInputType.Keyboard
    D(input).props.UserInputState = Enum.UserInputState[if down then 'Begin' else 'End']
    D(input).props.Position = v3(640, 360, 0)
    local taken = false
    for action, a in D(services.ContextActionService).acts or {} do
        for _, k in a.keys do
            if k.Name == name then
                taken = true
                local before = ctx
                ctx = a.ctx
                later(a.fn, action, D(input).props.UserInputState, input)
                ctx = before
            end
        end
    end
    fire(sig(D(services.UserInputService), if down then 'InputBegan' else 'InputEnded'), input, taken)
    if name == 'Space' and down then
        fire(sig(D(services.UserInputService), 'JumpRequest'))
        local hu = humanOf(get(me, 'Character'))
        if hu and humans[hu] then humans[hu].jump = true end
    end
end

---------------------------------------------------------------------------------------------- the screen
local function abs(x)                           -- where it is on a screen of 1280 by 720
    local d = D(x)
    local up = d.parent and D(d.parent)
    if not up or not isA(up, 'GuiBase2d') then return v2(0, 0), v2(0, 0) end
    local at, room
    if isA(up, 'GuiObject') then at, room = abs(up.self) elseif up.class == 'ScreenGui' then
        at, room = v2(0, if get(up.self, 'IgnoreGuiInset') then 0 else 58), v2(1280, if get(up.self, 'IgnoreGuiInset') then 720 else 662)
    else
        local s = get(up.self, 'Size')
        at, room = v2(0, 0), if typeOf(s) == 'UDim2' then v2(s.X.Offset + s.X.Scale * 50, s.Y.Offset + s.Y.Scale * 50) else v2(400, 300)
    end
    local list, pad, scale
    for _, c in up.children do
        local class = D(c).class
        if class == 'UIListLayout' or class == 'UIGridLayout' then list = c elseif class == 'UIPadding' then pad = c end
    end
    for _, c in d.children do if D(c).class == 'UIScale' then scale = get(c, 'Scale') end end
    if pad then
        local function px(u, w) return u.Scale * w + u.Offset end
        local l, r, t, b = px(get(pad, 'PaddingLeft'), room.X), px(get(pad, 'PaddingRight'), room.X), px(get(pad, 'PaddingTop'), room.Y), px(get(pad, 'PaddingBottom'), room.Y)
        at, room = v2(at.X + l, at.Y + t), v2(math.max(0, room.X - l - r), math.max(0, room.Y - t - b))
    end
    local function measure(y)
        local s = if list and D(list).class == 'UIGridLayout' then get(list, 'CellSize') else get(y, 'Size')
        local w, h = s.X.Scale * room.X + s.X.Offset, s.Y.Scale * room.Y + s.Y.Offset
        local auto = get(y, 'AutomaticSize').Name
        if auto ~= 'None' then
            local text = member(D(y).class, 'props', 'Text') and get(y, 'Text') or ''
            if auto ~= 'Y' then w = math.max(w, #text * 9) end
            if auto ~= 'X' then h = math.max(h, 20) end
        end
        return w, h
    end
    local w, h = measure(x)
    local p, a = get(x, 'Position'), get(x, 'AnchorPoint')
    local px, py = at.X + p.X.Scale * room.X + p.X.Offset - a.X * w, at.Y + p.Y.Scale * room.Y + p.Y.Offset - a.Y * h
    if list then
        local mates = {}
        for i, c in up.children do if isA(D(c), 'GuiObject') and get(c, 'Visible') then table.insert(mates, {c, get(c, 'LayoutOrder'), i}) end end
        table.sort(mates, function(m, n) return if m[2] == n[2] then m[3] < n[3] else m[2] < n[2] end)
        local grid = D(list).class == 'UIGridLayout'
        local across = grid or get(list, 'FillDirection').Name == 'Horizontal'
        local gap = if grid then get(list, 'CellPadding').X.Offset else get(list, 'Padding').Offset
        local cx, cy, total, row = 0, 0, 0, 0
        if not grid then
            for i, m in mates do local mw, mh = measure(m[1]) total += (if across then mw else mh) + (if i > 1 then gap else 0) end
            local side = get(list, if across then 'HorizontalAlignment' else 'VerticalAlignment').Name
            local free = (if across then room.X else room.Y) - total
            local lead = if side == 'Center' then free / 2 elseif side == 'Right' or side == 'Bottom' then free else 0
            if across then cx = lead else cy = lead end
        end
        for _, m in mates do
            local mw, mh = measure(m[1])
            if grid and cx > 0 and cx + mw > room.X + 1 then cx, cy = 0, cy + row + gap end
            if m[1] == x then break end
            row = mh
            if across then cx += mw + gap else cy += mh + gap end
        end
        if not grid then
            local side = get(list, if across then 'VerticalAlignment' else 'HorizontalAlignment').Name
            local free = if across then room.Y - h else room.X - w
            local lead = if side == 'Center' then free / 2 elseif side == 'Right' or side == 'Bottom' then free else 0
            if across then cy = lead else cx = lead end
        end
        px, py = at.X + cx, at.Y + cy
    end
    if scale then
        px, py = px + a.X * w * (1 - scale), py + a.Y * h * (1 - scale)
        w, h = w * scale, h * scale
    end
    return v2(px, py), v2(w, h)
end
function X.shown(x)                         -- is it on the screen, or on a sign in the world
    local d = D(x)
    if hidden(d) then return false end
    while d do
        if isA(d, 'GuiObject') and not get(d.self, 'Visible') then return false end
        if isA(d, 'LayerCollector') then return get(d.self, 'Enabled') and inGame(d) and not under(d, services.StarterGui) end
        d = d.parent and D(d.parent)
        if d and d.seen and d.seen.gone then return false end
    end
    return false
end
GET.GuiBase2d = {AbsolutePosition = function(x) return if isA(D(x), 'GuiObject') then (abs(x)) else v2(0, 0) end, AbsoluteSize = function(x) if isA(D(x), 'GuiObject') then local _, s = abs(x) return s end return v2(1280, 662) end}
GET.TextLabel = {TextBounds = function(x) return v2(#get(x, 'Text') * get(x, 'TextSize') * .5, get(x, 'TextSize')) end, TextFits = function() return true end, ContentText = function(x) return (get(x, 'Text'):gsub('<[^>]+>', '')) end}
GET.TextButton, GET.TextBox = GET.TextLabel, GET.TextLabel
METHODS.TextBox = {
    CaptureFocus = function(x) D(x).focus = true fire(sig(D(x), 'Focused')) end, IsFocused = function(x) return D(x).focus == true end,
    ReleaseFocus = function(x, enter) if D(x).focus then D(x).focus = false fire(sig(D(x), 'FocusLost'), enter == true) end end,
}

---------------------------------------------------------------------------------------------- players
X.LIMBS = {
    {'HumanoidRootPart', 2, 2, 1, 0, 0}, {'UpperTorso', 2, 1.6, 1, 0, .2}, {'LowerTorso', 2, .4, 1, 0, -.8}, {'Head', 1.2, 1.2, 1.2, 0, 1.5}, {'LeftUpperArm', 1, 1.2, 1, -1.5, .4},
    {'RightUpperArm', 1, 1.2, 1, 1.5, .4}, {'LeftLowerArm', 1, 1, 1, -1.5, -.4}, {'RightLowerArm', 1, 1, 1, 1.5, -.4}, {'LeftHand', 1, .3, 1, -1.5, -.9}, {'RightHand', 1, .3, 1, 1.5, -.9},
    {'LeftUpperLeg', 1, 1.2, 1, -.5, -1.6}, {'RightUpperLeg', 1, 1.2, 1, .5, -1.6}, {'LeftLowerLeg', 1, 1.2, 1, -.5, -2.2}, {'RightLowerLeg', 1, 1.2, 1, .5, -2.2}, {'LeftFoot', 1, .3, 1, -.5, -2.85}, {'RightFoot', 1, .3, 1, .5, -2.85},
}
-- How an R15 body hangs together: from which part, the name of the Motor6D in the limb, and where it turns
X.HANGS = {
    LowerTorso = {'HumanoidRootPart', 'Root', 0, -.8}, UpperTorso = {'LowerTorso', 'Waist', 0, -.6}, Head = {'UpperTorso', 'Neck', 0, .95},
    LeftUpperArm = {'UpperTorso', 'LeftShoulder', -1.1, .8}, LeftLowerArm = {'LeftUpperArm', 'LeftElbow', -1.5, 0}, LeftHand = {'LeftLowerArm', 'LeftWrist', -1.5, -.8},
    RightUpperArm = {'UpperTorso', 'RightShoulder', 1.1, .8}, RightLowerArm = {'RightUpperArm', 'RightElbow', 1.5, 0}, RightHand = {'RightLowerArm', 'RightWrist', 1.5, -.8},
    LeftUpperLeg = {'LowerTorso', 'LeftHip', -.5, -1}, LeftLowerLeg = {'LeftUpperLeg', 'LeftKnee', -.5, -1.9}, LeftFoot = {'LeftLowerLeg', 'LeftAnkle', -.5, -2.7},
    RightUpperLeg = {'LowerTorso', 'RightHip', .5, -1}, RightLowerLeg = {'RightUpperLeg', 'RightKnee', .5, -1.9}, RightFoot = {'RightLowerLeg', 'RightAnkle', .5, -2.7},
}
function X.spawnAt(player)
    local spots, team = {}, get(player, 'Team')
    each(workspace, function(x)
        if D(x).class == 'SpawnLocation' and get(x, 'Enabled') and (get(x, 'Neutral') or team) then table.insert(spots, x) end
    end)
    local own = get(player, 'RespawnLocation')
    if own and inGame(D(own)) then return frameOf(own) + v3(0, sizeOf(own).Y / 2 + 3, 0) end
    if #spots == 0 then return CF.new(0, 103, 0) end
    return frameOf(spots[1]) + v3(0, sizeOf(spots[1]).Y / 2 + 3, 0)
end
local function load(player)
    local before = ctx
    ctx = SERVER
    local old = get(player, 'Character')
    if old then
        fire(sig(D(player), 'CharacterRemoving'), old)
        destroy(old)
    end
    if D(player).bag then destroy(D(player).bag) end
    local bag = new('Backpack')
    D(player).bag = bag
    local model = new('Model', get(player, 'Name'))
    local at = X.spawnAt(player)
    local first
    local made = {}
    for _, l in X.LIMBS do
        local p = new('Part', l[1])
        D(p).props.Size, D(p).props.CFrame = v3(l[2], l[3], l[4]), product(at, CF.new(l[5], l[6], 0))
        D(p).props.CanCollide = l[1] == 'UpperTorso' or l[1] == 'Head'
        D(p).props.Transparency = if l[1] == 'HumanoidRootPart' then 1 else 0
        setParent(p, model)
        made[l[1]] = {p, l[5], l[6]}
        if not first then
            first = p
            local a = new('Attachment', 'RootAttachment')
            setParent(a, p)
        end
    end
    for name, h in X.HANGS do
        local m, a, b = new('Motor6D', h[2]), made[h[1]], made[name]
        D(m).props.Part0, D(m).props.Part1 = a[1], b[1]
        D(m).props.C0, D(m).props.C1 = CF.new(h[3] - a[2], h[4] - a[3], 0), CF.new(h[3] - b[2], h[4] - b[3], 0)
        setParent(m, b[1])
    end
    local hu, starter = new('Humanoid'), services.StarterPlayer
    for k, from in {WalkSpeed = 'CharacterWalkSpeed', JumpPower = 'CharacterJumpPower', JumpHeight = 'CharacterJumpHeight', UseJumpPower = 'CharacterUseJumpPower'} do D(hu).props[k] = get(starter, from) end
    D(hu).props.HipHeight, D(hu).props.DisplayName = 2, get(player, 'Name')
    D(hu).props.RigType = Enum.HumanoidRigType.R15
    setParent(new('Animator'), hu)
    setParent(hu, model)
    D(model).props.PrimaryPart = first
    for _, s in D(find(starter, function(d) return d.class == 'StarterCharacterScripts' end)).children do setParent(clone(s), model) end
    D(player).props.Character = model
    humans[hu] = {v = v3(0, 0, 0), state = 'Running', of = model, player = player}
    setParent(model, workspace)
    for _, box in {services.StarterPack, D(player).gear} do for _, t in D(box).children do setParent(clone(t), bag) end end
    setParent(bag, player)
    if player == me then
        local gui = D(player).gui
        for _, g in table.clone(D(gui).children) do if D(g).starter and get(g, 'ResetOnSpawn') then destroy(g) end end
        for _, g in D(services.StarterGui).children do
            if not isA(D(g), 'ScreenGui') or get(g, 'ResetOnSpawn') or not D(player).once then
                local c = clone(g)
                D(c).starter = true
                setParent(c, gui)
            end
        end
        D(player).once = true
    end
    sig(D(hu), 'Died'):Connect(function()
        pause(get(players, 'RespawnTime'))
        if get(player, 'Character') == model and get(players, 'CharacterAutoLoads') then load(player) end
    end)
    fire(sig(D(player), 'CharacterAdded'), model)
    fire(sig(D(player), 'CharacterAppearanceLoaded'), model)
    ctx = before
end
local mouse
METHODS.Player = {
    LoadCharacter = load, LoadCharacterAsync = load,
    DistanceFromCharacter = function(p, at) local c = get(p, 'Character') return if c then (c:GetPivot().Position - at).Magnitude else 0 end,
    HasAppearanceLoaded = function() return true end, IsFriendsWith = function() return false end,
    Kick = function() fail('A build may not kick anybody', 2) end,
    GetMouse = function() fail('Use UserInputService instead of GetMouse', 2) end,
}
METHODS.Players = {
    GetPlayers = function(x) local all = {} for _, p in D(x).children do if D(p).class == 'Player' then table.insert(all, p) end end return all end,
    GetPlayerFromCharacter = function(x, c) if c == nil then return nil end for _, p in x:GetPlayers() do if get(p, 'Character') == c then return p end end return nil end,
    GetPlayerByUserId = function(x, id) for _, p in x:GetPlayers() do if get(p, 'UserId') == id then return p end end return nil end,
    GetNameFromUserIdAsync = function() return 'Player' end,
}
GET.Players = {LocalPlayer = function() return if ctx.side == 'client' then me else nil end}
function X.join(name, id)
    local p = new('Player', name)
    D(p).props.UserId, D(p).props.DisplayName = id, name
    local gui, gear, code = new('PlayerGui'), new('StarterGear'), new('PlayerScripts')
    D(p).gui, D(p).gear = gui, gear
    setParent(gui, p) setParent(gear, p) setParent(code, p)
    me = me or p
    if p == me then for _, s in D(find(services.StarterPlayer, function(d) return d.class == 'StarterPlayerScripts' end)).children do setParent(clone(s), code) end end
    setParent(p, players)
    fire(sig(D(players), 'PlayerAdded'), p)
    drain()                                     -- the scripts hear of the player before he has a body
    X.forward(.1)
    if get(players, 'CharacterAutoLoads') then load(p) end
    return p
end
function X.friend(i, name)                            -- joins while the clock is running, so nothing here may move the time on
    name = name or 'Friend' .. i
    local p = new('Player', name)
    D(p).near = false
    D(p).props.UserId, D(p).props.DisplayName = 100 + i, name
    local gui, gear = new('PlayerGui'), new('StarterGear')
    D(p).gui, D(p).gear = gui, gear
    setParent(gui, p) setParent(gear, p)
    setParent(p, players)
    fire(sig(D(players), 'PlayerAdded'), p)
    pause(.1)
    load(p)
    return p
end
API.classes.StarterGear = {up = 'Instance', props = {}, calls = {}, events = {}, old = {}}

---------------------------------------------------------------------------------------------- scripts
for k, v in {
    Vector3 = V3, CFrame = CF, Color3 = C3,
    Enum = Enum,
    game = game, workspace = workspace, task = task, typeof = typeOf, type = X.rawType,
    math = math, string = string, table = table, coroutine = coroutine, utf8 = utf8, bit32 = bit32, buffer = buffer, vector = vector,
    pairs = pairs, ipairs = ipairs, next = next, select = select, unpack = table.unpack, tostring = tostring, tonumber = tonumber, setmetatable = setmetatable, getmetatable = getmetatable,
    rawget = rawget, rawset = rawset, rawequal = rawequal, rawlen = rawlen, error = error, assert = assert, pcall = pcall, xpcall = xpcall, newproxy = newproxy,
    os = {time = function() return 1800000000 + math.floor(now) end, clock = function() return now end, date = os.date, difftime = os.difftime},
    time = function() return now end, tick = function() return 1800000000 + now end, elapsedTime = function() return now end,
    __step = function()                         -- put into each loop, see studiowish.guarded
        steps += 1
        if steps > 3000000 then raise('Script timeout: exhausted allowed execution time. A loop needs task.wait()', 2) end
    end,
} do env[k] = v end
env.math = setmetatable({random = function(a, b) if not a then return draw(X.dice) end if not b then a, b = 1, a end if b < a then fail('invalid argument #2 to \'random\' (interval is empty)', 2) end return a + math.floor(draw(X.dice) * (b - a + 1)) end, randomseed = function() end}, {__index = math})
function X.printer(warned) return function(...)
    local all = table.pack(...)
    for i = 1, all.n do all[i] = tostring(all[i]) end
    if #prints < 30 then table.insert(prints, (if warned then 'warn ' else '') .. table.concat(all, ' ')) end
end end
env.print, env.warn = X.printer(false), X.printer(true)
X.modules = {server = {}, client = {}}
local function chunk(source, name, extra)
    local fn, why = loadstring(source, '=' .. name)
    if not fn then return nil, why end
    return setfenv(fn, setmetatable(extra, {__index = function(_, k) return env[k] end})), nil
end
function env.require(x)
    if typeOf(x) ~= 'Instance' or D(x).class ~= 'ModuleScript' then fail('require needs a ModuleScript of this build', 2) end
    local have = X.modules[ctx.side]
    if have[x] == nil then
        local before = ctx
        ctx = {side = ctx.side, name = D(x).props.Name}
        local fn, why = chunk(get(x, 'Source'), D(x).props.Name, {script = x})
        if not fn then ctx = before raise(why, 2) end
        have[x] = fn()
        ctx = before
        if have[x] == nil then fail(`Module code did not return exactly one value ({D(x).props.Name})`, 2) end
    end
    return have[x]
end
env.shared, env._G = nil, nil
local function side(x)                          -- where Roblox would run it, or nil
    local d = D(x)
    local way = get(x, 'RunContext').Name
    if d.class == 'Script' and way ~= 'Client' then
        return if under(d, workspace) or under(d, services.ServerScriptService) or d.parent and under(d, players) and x:FindFirstAncestorOfClass('Backpack') then 'server' else nil
    end
    if d.class == 'Script' then return if under(d, services.ReplicatedStorage) or under(d, workspace) or under(d, D(me).gui) then 'client' else nil end
    if not me then return nil end
    return if under(d, D(me).gui) or under(d, me) or get(me, 'Character') and under(d, get(me, 'Character')) or under(d, services.ReplicatedFirst) then 'client' else nil
end
function tryStart(x)
    local d = D(x)
    if d.class ~= 'Script' and d.class ~= 'LocalScript' then
        if d.class == 'Humanoid' and not humans[x] and under(d, workspace) then humans[x] = {v = v3(0, 0, 0), state = 'Running', of = d.parent} end
        return
    end
    if d.script or not get(x, 'Enabled') then return end
    local where = side(x)
    if not where then return end
    d.script = {side = where, name = d.props.Name}
    local before = ctx
    ctx = d.script
    local fn, why = chunk(get(x, 'Source'), d.props.Name, {script = x})
    if fn then later(fn) else note(why) end
    ctx = before
end
SET.BaseScript = {Enabled = function(x, on)
    put(x, 'Enabled', on)
    if not on and D(x).script then D(x).script.off = true D(x).script = nil elseif on and running then tryStart(x) end
end}

---------------------------------------------------------------------------------------------- time
local function follow()                         -- the ordinary camera
    if get(camera, 'CameraType').Name ~= 'Custom' then return end
    local c = me and get(me, 'Character')
    local root = c and find(c, function(d) return d.props.Name == 'HumanoidRootPart' end)
    if root then
        local hu = humanOf(c)
        local at = frameOf(root).Position + v3(0, 1.5, 0) + (if hu then get(hu, 'CameraOffset') else v3(0, 0, 0))
        put(camera, 'CFrame', look(at + v3(0, 5, 11.5), at))
        put(camera, 'Focus', CF.new(at))
    end
end
function X.boom()
    each(workspace, function(x)
        if D(x).class == 'Explosion' and not D(x).done then
            D(x).done = true
            local at, r = get(x, 'Position'), get(x, 'BlastRadius')
            for _, p in table.clone(refresh()) do
                local far = (METHODS.BasePart.GetClosestPointOnSurface(p, at) - at).Magnitude
                if far <= r then
                    fire(sig(D(x), 'Hit'), p, far)
                    local hu = D(p).parent and humanOf(D(p).parent)
                    if hu and get(x, 'DestroyJointRadiusPercent') > 0 and D(p).props.Name == 'HumanoidRootPart' then X.setHealth(hu, 0) end
                    if not hu and not get(p, 'Anchored') and get(x, 'BlastPressure') > 0 then
                        local away = frameOf(p).Position - at
                        local b = bodyOf(p)
                        b.v, b.rest = b.v + (if away.Magnitude > .1 then away.Unit else v3(0, 1, 0)) * 60, false
                    end
                end
            end
            task.delay(1, function() destroy(x) end)
        end
    end)
end
local function tick(dt)
    frame += 1
    now += dt
    local run = D(services.RunService)
    ctx = SERVER
    follow()
    for _, b in run.bound or {} do
        local before = ctx
        ctx = b.ctx
        start(b.fn, dt)
        ctx = before
    end
    fire(sig(run, 'RenderStepped'), dt) fire(sig(run, 'PreRender'), dt) fire(sig(run, 'PreAnimation'), dt)
    drain()
    fire(sig(run, 'Stepped'), now, dt) fire(sig(run, 'PreSimulation'), dt)
    drain()
    X.drives()
    local ahead = keys.W or keys.S or keys.A or keys.D
    local mineToo = me and humanOf(get(me, 'Character'))
    for hu, h in table.clone(humans) do
        if D(hu).locked or D(hu).parent and D(D(hu).parent).locked then humans[hu] = nil
        else
            h.keys = nil
            if hu == mineToo and ahead then
                local l = get(camera, 'CFrame').LookVector
                local f = v3(l.X, 0, l.Z).Unit
                local w = f * ((if keys.W then 1 else 0) - (if keys.S then 1 else 0)) + v3(-f.Z, 0, f.X) * ((if keys.D then 1 else 0) - (if keys.A then 1 else 0))
                if w.Magnitude > .01 then h.keys = w.Unit end
            end
            if h.seat and D(h.seat).class == 'VehicleSeat' and hu == mineToo then
                local t, s = (if keys.W then 1 else 0) - (if keys.S then 1 else 0), (if keys.D then 1 else 0) - (if keys.A then 1 else 0)
                for k, v in {Throttle = t, ThrottleFloat = t, Steer = s, SteerFloat = s} do put(h.seat, k, v) end
            end
            X.stepHuman(hu, h, dt)
            if h.healed ~= math.floor(now) and hu == mineToo then     -- Roblox gives one percent back each second
                h.healed = math.floor(now)
                if not h.dead and get(hu, 'Health') < get(hu, 'MaxHealth') then X.setHealth(hu, get(hu, 'Health') + get(hu, 'MaxHealth') / 100) end
            end
            X.touchHuman(hu, h)
        end
    end
    X.stepLoose(dt)
    X.boom()
    X.stepTweens(dt)
    each(workspace, function(x)
        local d = D(x)
        if d.class == 'ProximityPrompt' and d.held and now - d.held >= get(x, 'HoldDuration') then
            d.held = nil
            fire(sig(d, 'Triggered'), me)
            fire(sig(D(services.ProximityPromptService), 'PromptTriggered'), x, me)
        end
    end)
    drain()
    fire(sig(run, 'Heartbeat'), dt) fire(sig(run, 'PostSimulation'), dt)
    drain()
    local due, kept = {}, {}
    for _, w in waits do table.insert(if w.at <= now + 1e-6 and w.frame < frame then due else kept, w) end
    waits = kept
    table.sort(due, function(a, b) return a.at < b.at end)
    for _, w in due do
        if coroutine.status(w.co) == 'suspended' and not idle[w.co] and not (owners[w.co] and owners[w.co].off) then
            if w.args then resume(w.co, table.unpack(w.args, 1, w.args.n)) else resume(w.co, now - w.since) end
            drain()
        end
    end
end
METHODS.ProximityPrompt = {
    InputHoldBegin = function(x)
        local at = D(x).parent
        while at and not isA(D(at), 'PVInstance') and D(at).class ~= 'Attachment' do at = D(at).parent end
        local c = get(me, 'Character')
        if not get(x, 'Enabled') or not at or not c then return end
        local p = if D(at).class == 'Attachment' then at.WorldPosition else at:GetPivot().Position
        if (c:GetPivot().Position - p).Magnitude > get(x, 'MaxActivationDistance') + 2 then return end
        D(x).held = now
        fire(sig(D(x), 'PromptButtonHoldBegan'), me)
    end,
    InputHoldEnd = function(x) if D(x).held and now - D(x).held < get(x, 'HoldDuration') then D(x).held = nil end end,
}

---------------------------------------------------------------------------------------------- the rehearsal
METHODS.ChangeHistoryService = {
    TryBeginRecording = function(x, name) return name end, FinishRecording = function(x, name) D(x).last = name end, GetCanUndo = function(x) return D(x).last ~= nil, D(x).last end,
}
METHODS.ScriptEditorService = {GetEditorSource = function(_, x) return get(x, 'Source') end}
for _, name in {'ChangeHistoryService', 'ScriptEditorService'} do services[name] = new(name) end
env.ScriptEditorService = nil

local function json(v)
    local t = luaType(v)
    if t == 'string' then
        return '"' .. v:gsub('[%c"\\\127]', function(c) return string.format('\\u%04x', c:byte()) end) .. '"'
    elseif t == 'number' then
        return if v ~= v or v == math.huge or v == -math.huge then (if v == math.huge then '1e308' else '0') else string.format('%.9g', v)
    elseif t == 'boolean' then return tostring(v) elseif t == 'nil' then return 'null' end
    local list = {}
    if #v > 0 or next(v) == nil then
        for _, x in v do table.insert(list, json(x)) end
        return '[' .. table.concat(list, ',') .. ']'
    end
    for k, x in v do table.insert(list, json(tostring(k)) .. ':' .. json(x)) end
    return '{' .. table.concat(list, ',') .. '}'
end

-- The ordinary Baseplate
local function base()
    local plate = new('Part', 'Baseplate')
    local p = D(plate).props
    p.Size, p.CFrame, p.Anchored, p.Color, p.Locked = v3(2048, 16, 2048), CF.new(0, -8, 0), true, C3.fromRGB(91, 91, 91), true
    setParent(plate, workspace)
    local pad = new('SpawnLocation')
    p = D(pad).props
    p.Size, p.CFrame, p.Anchored, p.Color, p.Duration = v3(12, 1, 12), CF.new(0, .5, 0), true, C3.fromRGB(163, 162, 165), 0
    setParent(pad, workspace)
end
base()

local function sample(v, refs)
    local t = typeOf(v)
    if t == 'string' or t == 'boolean' then return v elseif t == 'number' then return if v == math.huge then 1e30 else v end
    if t == 'Vector3' then return {'V3', v.X, v.Y, v.Z} elseif t == 'Vector2' then return {'V2', v.X, v.Y} elseif t == 'Color3' then return {'C3', v.R, v.G, v.B}
    elseif t == 'CFrame' then return {'CF', table.unpack(v)} elseif t == 'UDim2' then return {'U2', v.X.Scale, v.X.Offset, v.Y.Scale, v.Y.Offset} elseif t == 'UDim' then return {'U1', v.Scale, v.Offset}
    elseif t == 'EnumItem' then return {'E', rawget(v, 'Of'), v.Name} elseif t == 'NumberRange' then return {'NR', v.Min, v.Max}
    elseif t == 'NumberSequence' then
        local all = {'NS'}
        for _, k in v.Keypoints do table.insert(all, {k.Time, k.Value, k.Envelope}) end
        return all
    elseif t == 'ColorSequence' then
        local all = {'CS'}
        for _, k in v.Keypoints do table.insert(all, {k.Time, k.Value.R, k.Value.G, k.Value.B}) end
        return all
    elseif t == 'Font' then return {'F', v.Family, v.Weight.Name, v.Style.Name}
    elseif t == 'PhysicalProperties' then return {'PP', v.Density, v.Friction, v.Elasticity, v.FrictionWeight, v.ElasticityWeight}
    elseif t == 'Instance' then return {'R', refs(v)} end
    return nil
end

function X.construct()                      -- run the model's plan here and give back what it made, as data
    local had = {}
    each(game, function(x) had[x] = true end)
    local root = new('Folder', q.name)
    setParent(root, workspace)
    local shared, store = new('Folder', q.name), new('Folder', q.name)
    setParent(shared, services.ReplicatedStorage) setParent(store, services.ServerStorage)
    local slips = {}
    local function make(class, parent, props)
        if class == 'Folder' and typeOf(props) == 'table' and props.Name == q.name then       -- the folders of this build are there already
            local own = if parent == nil or parent == workspace then root elseif parent == services.ReplicatedStorage then shared elseif parent == services.ServerStorage then store else nil
            if own then return own end
        end
        local x = env.Instance.new(class)
        if isA(D(x), 'BasePart') then x.Anchored, x.Material = true, Enum.Material.SmoothPlastic end
        if props and typeOf(props) ~= 'table' then fail('make(class, parent, {properties})', 2) end
        local late = {}
        local function set(k, v)                -- all mistakes at once, not one in each round
            if k == 'AnchorPoint' and typeOf(v) == 'UDim2' then v = v2(v.X.Scale, v.Y.Scale)
            elseif k == 'AnchorPoint' and typeOf(v) == 'Vector3' then v = v2(v.X, v.Y)
            elseif typeOf(v) == 'Vector2' and (k == 'Size' or k == 'Position') and isA(D(x), 'GuiBase') then v = ud2(0, v.X, 0, v.Y) end
            local ok, why = pcall(function() x[k] = v end)
            if not ok and #slips < 8 then table.insert(slips, `{debug.info(3, 's')}, line {debug.info(3, 'l')}: {(tostring(why):gsub('^[^:]*:%d+: ', ''))}`) end
        end
        for k, v in props or {} do
            if k == 'Position' or k == 'CFrame' or k == 'Orientation' or k == 'Part0' or k == 'Part1' or k == 'Parent' then late[k] = v else set(k, v) end
        end
        for _, k in {'CFrame', 'Position', 'Orientation', 'Part0', 'Part1'} do if late[k] ~= nil then set(k, late[k]) end end
        x.Parent = if parent == nil or parent == workspace then root else parent
        return x
    end
    local function weld(a, b) return make('WeldConstraint', a, {Part0 = a, Part1 = b}) end
    -- A figure that can walk: the feet stand at `at`
    local function npc(name, parent, at, look_)
        look_ = look_ or {}
        local model = make('Model', parent, {Name = name})
        local skin, shirt, legs = look_.skin or C3.fromRGB(234, 184, 146), look_.shirt or C3.fromRGB(70, 130, 200), look_.legs or C3.fromRGB(45, 60, 90)
        local c = CF.new(at + v3(0, 3, 0)) * CF.Angles(0, math.rad(look_.turn or 0), 0)
        local function limb(n, size, x, y, color, see)
            return make('Part', model, {Name = n, Size = size, CFrame = c * CF.new(x, y, 0), Color = color, Anchored = false, CanCollide = n == 'Torso' or n == 'Head', Transparency = see or 0})
        end
        local root_ = limb('HumanoidRootPart', v3(2, 2, 1), 0, 0, skin, 1)
        local torso = limb('Torso', v3(2, 2, 1), 0, 0, shirt)
        local head = limb('Head', v3(1.2, 1.2, 1.2), 0, 1.6, skin)
        make('SpecialMesh', head, {MeshType = Enum.MeshType.Head, Scale = v3(1.1, 1.1, 1.1)})
        make('Decal', head, {Name = 'face', Texture = 'rbxasset://textures/face.png', Face = Enum.NormalId.Front})
        local function joint(n, a, b)
            local m = make('Motor6D', a, {Name = n, C0 = frameOf(a):ToObjectSpace(frameOf(b))})
            m.Part0, m.Part1 = a, b
        end
        joint('RootJoint', root_, torso)
        joint('Neck', torso, head)
        for _, l in {{'Left Arm', -1.5, 0, shirt, 'Left Shoulder'}, {'Right Arm', 1.5, 0, shirt, 'Right Shoulder'}, {'Left Leg', -.5, -2, legs, 'Left Hip'}, {'Right Leg', .5, -2, legs, 'Right Hip'}} do
            joint(l[5], torso, limb(l[1], v3(1, 2, 1), l[2], l[3], l[4]))
        end
        make('Humanoid', model, {DisplayName = look_.title or name, WalkSpeed = look_.speed or 10})
        model.PrimaryPart = root_
        return model
    end
    local fn, why = chunk(q.build, 'build', {make = make, weld = weld, npc = npc, root = root, shared = shared, store = store, rgb = C3.fromRGB, v3 = V3.new, v2 = env.Vector2.new, cf = CF.new, script = false})
    if not fn then return {bad = why} end
    local ok, bad = xpcall(fn, function(e) return tostring(e) end)
    if not ok then table.insert(slips, bad) end
    if #slips > 0 then return {bad = table.concat(slips, '\n- ')} end
    each(root, function(x)                      -- writing that looks away from where the player comes from, on a flat board
        local p = D(x).parent
        if D(x).class == 'SurfaceGui' and p and isA(D(p), 'BasePart') and sizeOf(p).Z < 2 and (get(x, 'Face').Name == 'Front' or get(x, 'Face').Name == 'Back') then
            local n = frameOf(p).LookVector * (if get(x, 'Face').Name == 'Front' then 1 else -1)
            if n:Dot(frameOf(p).Position * v3(1, 0, 1)) > 0 then x.Face = if get(x, 'Face').Name == 'Front' then Enum.NormalId.Back else Enum.NormalId.Front end
        end
    end)
    if q.origin and (q.origin[1] ~= 0 or q.origin[2] ~= 0 or q.origin[3] ~= 0) then
        each(root, function(p) if isA(D(p), 'BasePart') then place(p, frameOf(p) + v3(q.origin[1], q.origin[2], q.origin[3])) D(p).set.CFrame = true end end)
    end
    for _, s in q.scripts do
        local x = new(({server = 'Script', client = 'LocalScript', module = 'ModuleScript'})[s.kind], s.name)
        D(x).props.Source = s.source
        local home
        if s.into then
            home = find(root, function(d) return d.props.Name == s.into end, true) or find(services.StarterPack, function(d) return d.props.Name == s.into end, true)
                or find(services.StarterGui, function(d) return d.props.Name == s.into end, true) or find(store, function(d) return d.props.Name == s.into end, true)
            if not home then return {bad = `There is no {s.into} for the script {s.name}`} end
        elseif s.kind == 'module' then home = shared else
            local top = if s.kind == 'server' then services.ServerScriptService else find(services.StarterPlayer, function(d) return d.class == 'StarterPlayerScripts' end)
            home = find(top, function(d) return d.props.Name == q.name end)
            if not home then home = new('Folder', q.name) setParent(home, top) end
        end
        setParent(x, home)
    end
    for _, f in {shared, store, root} do
        local wanted = false                    -- a script that waits for its folder gets it, also when nothing is in it yet
        for _, c in q.scripts do if c.source:find(if f == shared then 'ReplicatedStorage' elseif f == store then 'ServerStorage' else 'workspace', 1, true) then wanted = true end end
        if #D(f).children == 0 and not wanted then destroy(f) end
    end
    local list, id, sets, stray = {}, {}, {}, {}
    local function trace(x)
        local names = {}
        while x and x ~= game do table.insert(names, 1, {D(x).props.Name, 1}) x = D(x).parent end
        return names
    end
    local function refs(x) return id[x] or trace(x) end
    each(game, function(x)
        if not had[x] and x ~= game and under(D(x), game) then
            table.insert(list, x)
            id[x] = #list
        end
    end)
    local out = {}
    for i, x in list do
        local d, props = D(x), {}
        for k in d.set do
            if k == 'Name' or k == 'Source' or k == 'Parent' or (k == 'Position' or k == 'Orientation' or k == 'Rotation') and (isA(d, 'BasePart') or isA(d, 'Attachment')) then continue end
            local v = sample(if k == 'CFrame' then frameOf(x) else d.props[k], refs)
            if v ~= nil then props[k] = v end
        end
        local tags_ = {}
        for t in d.tags do table.insert(tags_, t) end
        local attrs = {}
        for k, v in d.attrs do attrs[k] = sample(v, refs) end
        if d.parent == workspace then table.insert(stray, d.props.Name) end
        table.insert(out, {op = 'new', id = i, up = refs(d.parent), class = d.class, name = d.props.Name, props = {props}, attrs = {attrs}, tags = tags_, source = d.props.Source})
    end
    each(game, function(x)
        if had[x] and next(D(x).set) then
            local props, old = {}, {}
            for k in D(x).set do
                if k == 'Position' or k == 'Orientation' or k == 'Name' then continue end
                props[k] = sample(if k == 'CFrame' then frameOf(x) else D(x).props[k], refs)
                old[k] = sample(default(D(x).class, k, member(D(x).class, 'props', k)), refs)
            end
            table.insert(sets, {op = 'set', at = trace(x), name = D(x).props.Name, props = {props}, old = {old}, class = D(x).class})
        end
    end)
    return {tree = out, sets = sets, stray = stray}
end

function X.put_()
    for _, ops in q.trees do
        local fn, why = chunk(q.writer, 'put', {q = {ops = ops, mark = 'rehearsal'}})
        if not fn then return why end
        local said = fn()
        if said ~= 'TP:built:rehearsal' then return said end
    end
    return nil
end
local aim
do
    local usual = follow
    follow = function()
        usual()
        if aim and get(camera, 'CameraType').Name == 'Custom' then
            local at = if D(aim).locked then nil else frameOf(camera).Position
            if at then
                local low, high = bounds(aim)
                if low then put(camera, 'CFrame', look(at, (low + high) / 2)) end
            end
        end
    end
end
function X.forward(seconds, stop)
    local goal = now + seconds
    while now < goal - 1e-6 and not (stop and stop()) do tick(STEP) end
end
function X.onstage()
    running = true
    ctx = SERVER
    each(game, tryStart)
    drain()
    X.forward(.2)
    X.join('Player1', 1)
    drain()
end

if q.mode == 'build' then
    print(json(X.construct()))
    return
end
local lab = q.mode == 'lab'
local bad = not lab and X.put_()
if bad then print(json({bad = bad, errors = errors})) return end
for _, x in q.given or {} do local s = D(services[x[1]]) s.props[x[2]] = x[3] end
local before = {}
each(workspace, function(x) if isA(D(x), 'BasePart') then before[x] = frameOf(x) end end)
if not lab then X.onstage() end
if q.mode == 'idle' then                        -- nobody does anything: does it stand, does it run, is it on the screen
    local fell, off, blank = {}, {}, {}
    X.forward(4)
    for x, c in before do
        if get(x, 'Anchored') == false and not (D(x).parent and humanOf(D(x).parent)) and (D(x).locked or frameOf(x)[2] < c[2] - 3) then table.insert(fell, D(x).props.Name) end
    end
    ctx = {side = 'client', name = 'judge'}
    each(D(me).gui, function(x)
        if isA(D(x), 'GuiObject') and X.shown(x) and not find(D(x).parent, function(d) return d.class == 'UIListLayout' or d.class == 'UIGridLayout' end) then
            local top = D(x).parent
            while top and not isA(D(top), 'LayerCollector') do top = D(top).parent end
            if top and D(top).class == 'ScreenGui' and not x:FindFirstAncestorWhichIsA('ScrollingFrame') then
                local at, size = abs(x)
                if at.X < -2 or at.Y < -2 or at.X + size.X > 1282 or at.Y + size.Y > 722 then table.insert(off, `{D(x).props.Name} ({math.floor(at.X)}, {math.floor(at.Y)}, {math.floor(size.X)} x {math.floor(size.Y)} of 1280 x 720)`) end
                if size.X < 1 or size.Y < 1 then table.insert(blank, D(x).props.Name) end
            end
        end
    end)
    local hu = humanOf(get(me, 'Character'))
    local alive_ = hu and get(hu, 'Health') > 0
    local at = hu and frameOf(find(D(hu).parent, function(d) return d.props.Name == 'HumanoidRootPart' end)).Position
    print(json({fell = fell, off = off, blank = blank, errors = errors, prints = prints, alive = alive_ or false, at = at and {at.X, at.Y, at.Z}}))
    return
end

X.side_ = {side = 'client', name = 'judge', mute = false}
local host = {
    keep = function(x) X.partial = x end,
    run = services.RunService, game = game, workspace = workspace, task = task,
    clock = function() return now end,
    sleep = function(n)
        if n > 45 and #X.tweens == 0 then         -- hours pass in larger steps
            pause(5)
            local goal = now + n - 10
            while now < goal do D(services.RunService).fast = true pause(0) end
            D(services.RunService).fast = false
            pause(5)
        else pause(n) end
    end,
    key = function(name, down) key(name, down) end,
    prompt = function(p, who)
        if who and who ~= me then               -- another player: his client is not here, only what the server hears of him
            local at = p:FindFirstAncestorWhichIsA('PVInstance')
            if not get(p, 'Enabled') or not at or (get(who, 'Character'):GetPivot().Position - at:GetPivot().Position).Magnitude > get(p, 'MaxActivationDistance') + 4 then return end
            pause(get(p, 'HoldDuration'))
            fire(sig(D(p), 'Triggered'), who)
            fire(sig(D(services.ProximityPromptService), 'PromptTriggered'), p, who)
            return
        end
        p:InputHoldBegin() pause(get(p, 'HoldDuration') + .05) p:InputHoldEnd()
    end,
    click = function(c, x, who)
        if who and who ~= me then fire(sig(D(c), 'MouseClick'), who) return end
        if (get(me, 'Character'):GetPivot().Position - (bounds(x) and (select(1, bounds(x)) + select(2, bounds(x))) / 2 or x:GetPivot().Position)).Magnitude > get(c, 'MaxActivationDistance') + 8 then return end
        fire(sig(D(c), 'MouseHoverEnter'), me)
        fire(sig(D(c), 'MouseClick'), me)
    end,
    press = function(b)
        if get(b, 'Active') == false and get(b, 'Interactable') == false then return end
        for _, name in {'MouseEnter', 'MouseButton1Down', 'MouseButton1Up', 'MouseButton1Click'} do fire(sig(D(b), name), 640, 360) end
        fire(sig(D(b), 'Activated'), nil, 1)
        key('MouseButton1', true) key('MouseButton1', false)
    end,
    give = function(name, n, who)
        local me = who or me
        local want, found = (name:lower():gsub('[%s_%-]', '')), false
        local was = ctx
        ctx = SERVER
        each(me, function(x) if isA(D(x), 'ValueBase') and (D(x).props.Name:lower():gsub('[%s_%-]', '')) == want then x.Value = n found = true end end)
        for _, x in {me, get(me, 'Character')} do
            if not found then for k in x:GetAttributes() do if (k:lower():gsub('[%s_%-]', '')) == want then x:SetAttribute(k, n) found = true end end end
        end
        if name:lower() == 'health' and not found then X.setHealth(humanOf(get(me, 'Character')), n) found = true end
        if name == 'sky.time' then services.Lighting.ClockTime = n found = true end
        if q.control and not found then me:SetAttribute(name,n) found = true end
        ctx = was
        return if found or n == 0 then nil else `the player has no {name} to set`
    end,
    friends = function(n, stat, at)              -- more players come into the game: Friend1, Friend2 and so on
        local was = ctx
        for i = 1, n do
            ctx = SERVER
            local p = X.friend(i)
            ctx = SERVER
            if stat then p:SetAttribute(stat, i * 10) end
            get(p, 'Character'):PivotTo(CF.new(if at then at + v3(i * 2.6 - 1, 0, 1.5) else v3(70, 3.1, 40 + i * 5)))
        end
        ctx = was
        pause(.4)
        return nil
    end,
    kill = function(who) local was = ctx ctx = SERVER X.setHealth(humanOf(get(who or me, 'Character')), 0) ctx = was end,
    compile = function(source, extra) return chunk(source, 'play', extra) end,
    lone = function(x)                          -- a LocalScript made or changed it, so nobody else has it like that
        local d = D(x)
        local body = D(me).props.Character
        if body and d.parent == body and isA(d, 'BasePart') then       -- an arm that a LocalScript bends
            for _, limb in D(body).children do for _, j in D(limb).children do if D(j).alone and isA(D(j), 'JointInstance') and table.find(joined(D(j).props.Part1), x) and D(j).props.Part1 ~= x and D(limb).props.Name:sub(1, 4) == d.props.Name:sub(1, 4) then return true end end end
        end
        return (d.alone or d.near or d.seen ~= nil and next(d.seen) ~= nil) and not under(d, D(me).gui) or false
    end,
    line = function()                           -- which line of the play is running
        for level = 1, 40 do
            local from, n = debug.info(level, 'sl')
            if not from then return nil end
            if from == 'play' then return n end
        end
        return nil
    end,
    server = function(fn)                       -- what happens to another player happens on the server
        local was, done, bad = ctx, false, nil
        ctx = SERVER
        start(function() local ok, why = pcall(fn) bad = not ok and why or nil done = true end)
        ctx = was
        while not done do pause(0) end
        if bad then raise(bad, 0) end
    end,
    second = function(i)
        local was = ctx
        ctx = SERVER
        local p = X.friend(i, 'Player' .. (i + 1))
        ctx = was
        return p
    end,
    quit = function(p)
        local was = ctx
        ctx = SERVER
        fire(sig(D(players), 'PlayerRemoving'), p)
        drain()
        local c = get(p, 'Character')
        if c then fire(sig(D(p), 'CharacterRemoving'), c) drain() destroy(c) end
        destroy(p)
        ctx = was
    end,
    write = function(b, text) b:CaptureFocus() pause(.05) put(b, 'Text', text) pause(.05) b:ReleaseFocus(true) end,
    swing = function(t) t:Activate() end,
    look = function(x) aim = x end,
    puffs = function(p) return if D(p).burst and now - D(p).burst < math.max(.3, get(p, 'Lifetime').Max) then 1 else 0 end,
}
if lab then                                     -- lab/studio_fake.luau plays Studio itself with the same parts
    return chunk(q.lab, 'lab', {q = q, host = host, chunk = chunk, tick = tick, STEP = STEP, json = json, services = services, METHODS = METHODS, new = new, say = print, side = X.side_, onstage = X.onstage, make = setParent,
        as = function(who) ctx = who end, server = SERVER, errors = errors})()
end
local result, stopped
ctx = X.side_
local fn, why = chunk(q.judge, 'judge', {host = host, demand = q.demand, q = q})
if not fn then raise(why) end
owners[coroutine.running()] = X.side_
task.spawn(function()
    local ok, got = xpcall(fn, function(e) return tostring(e) .. '\n' .. debug.traceback() end)
    if ok then result = got else stopped = got end
end)
ctx = SERVER
local limit = q.limit or 90
while not result and not stopped and now < limit do
    tick(if D(services.RunService).fast then .5 else STEP)
    if D(services.RunService).fast then limit += .5 end
end
print(json({lines = result, stopped = stopped or (if result then nil else 'it took too long'), errors = errors, prints = prints, seconds = now, partial = if result then nil else X.partial}))
