-- menu | a button on the screen that opens a menu. Works with a finger, the mouse and a controller
-- has | out
-- text | text | Menu | the word on the button
-- key | letter | M | the key that opens it too
-- entries | entries |  | up to 6 lines. Each: {"text": "How to play", "does": "page", "says": "Walk into coins"}. does: page (shows `says`), music (turns the music off and on), sounds (turns all other sounds off and on), bag (shows the numbers he has, an inventory), link (sets off a linked block)
-- color | color | teal | its colour
=== build
local gui = make("ScreenGui", game.StarterGui, {Name = NAME .. "Gui", ResetOnSpawn = false, DisplayOrder = 5})
local function press(name, text, parent, props)
    local b = make("TextButton", parent, {Name = name, Text = text, BackgroundColor3 = COLOR, TextColor3 = CREAM, Font = "GothamBold", TextScaled = true, AutoButtonColor = true, Selectable = true})
    for key, value in props do b[key] = value end
    make("UITextSizeConstraint", b, {MaxTextSize = 24})
    make("UICorner", b, {CornerRadius = UDim.new(0, 12)})
    make("UIPadding", b, {PaddingLeft = UDim.new(0, 10), PaddingRight = UDim.new(0, 10), PaddingTop = UDim.new(0, 8), PaddingBottom = UDim.new(0, 8)})
    return b
end
press(NAME, TEXT, gui, {AnchorPoint = v2(0, .5), Position = UDim2.new(0, 12, .62, 0), Size = UDim2.new(0, 110, 0, 52)})
local panel = make("Frame", gui, {Name = NAME .. "Panel", AnchorPoint = v2(.5, .5), Position = UDim2.fromScale(.5, .5), Size = UDim2.fromScale(.5, .74), BackgroundColor3 = INK, BackgroundTransparency = .08, Visible = false})
make("UICorner", panel, {CornerRadius = UDim.new(0, 18)})
make("UISizeConstraint", panel, {MinSize = v2(280, 260), MaxSize = v2(620, 560)})
make("UIStroke", panel, {Color = COLOR, Thickness = 3})
local list = make("Frame", panel, {Name = "List", Position = UDim2.fromScale(.05, .05), Size = UDim2.fromScale(.42, .9), BackgroundTransparency = 1})
make("UIListLayout", list, {Padding = UDim.new(0, 8), SortOrder = "LayoutOrder"})
for i, entry in ENTRIES do press("Entry" .. i, entry.text, list, {Size = UDim2.new(1, 0, .13, 0), LayoutOrder = i}) end
press("Close", "Close", list, {Size = UDim2.new(1, 0, .13, 0), LayoutOrder = 20, BackgroundColor3 = STONE})
make("TextLabel", panel, {Name = "Page", Position = UDim2.fromScale(.51, .05), Size = UDim2.fromScale(.45, .9), BackgroundTransparency = 1, TextColor3 = CREAM, Font = "GothamMedium", TextSize = 22, TextWrapped = true, TextXAlignment = "Left", TextYAlignment = "Top", Text = ""})
make("RemoteEvent", shared, {Name = NAME .. "Pressed"})
=== server
--use happened
local last = {}
game:GetService("ReplicatedStorage"):WaitForChild("@BUILD@")[NAME .. "Pressed"].OnServerEvent:Connect(function(player, i)
    -- A player's PC can send anything: only an entry that is there, and not a hundred times a second
    if type(i) ~= "number" or not ENTRIES[i] or ENTRIES[i].does ~= "link" or time() < (last[player] or 0) then return end
    last[player] = time() + .4
    happened(player)
end)
game:GetService("Players").PlayerRemoving:Connect(function(player) last[player] = nil end)
=== client
local player = game:GetService("Players").LocalPlayer
local gui = player:WaitForChild("PlayerGui"):WaitForChild(NAME .. "Gui")
local button, panel = gui:WaitForChild(NAME), gui:WaitForChild(NAME .. "Panel")
local list, page = panel:WaitForChild("List"), panel:WaitForChild("Page")
local GuiService = game:GetService("GuiService")
local pressed = game:GetService("ReplicatedStorage"):WaitForChild("@BUILD@"):WaitForChild(NAME .. "Pressed")
local function open(yes)
    panel.Visible = yes
    GuiService.SelectedObject = if yes and GuiService:IsTenFootInterface() then list.Entry1 else nil   -- for a controller
end
button.Activated:Connect(function() open(not panel.Visible) end)
list:WaitForChild("Close").Activated:Connect(function() open(false) end)
game:GetService("ContextActionService"):BindAction(NAME, function(_, state)
    if state == Enum.UserInputState.Begin then open(not panel.Visible) end
end, false, Enum.KeyCode[KEY], Enum.KeyCode.ButtonSelect)
local off = {}
local function quiet(kind)                          -- music is every Sound in SoundService.Music, all else is a sound
    off[kind] = not off[kind]
    for _, top in {workspace, player, game:GetService("SoundService")} do
        for _, sound in top:GetDescendants() do
            if sound:IsA("Sound") and (sound.SoundGroup ~= nil and sound.SoundGroup.Name == "Music") == (kind == "music") then
                if not sound:GetAttribute("Loud") then sound:SetAttribute("Loud", sound.Volume) end
                sound.Volume = if off[kind] then 0 else sound:GetAttribute("Loud")
            end
        end
    end
    page.Text = (if kind == "music" then "Music" else "Sounds") .. (if off[kind] then " off" else " on")
end
local function bag()
    local lines = {}
    for name, n in player:GetAttributes() do
        if type(n) == "number" and n > 0 and name ~= "Checkpoint" then table.insert(lines, `{name}: {n}`) end
    end
    table.sort(lines)
    page.Text = if #lines > 0 then table.concat(lines, "\n") else "Empty"
end
for i, entry in ENTRIES do
    list:WaitForChild("Entry" .. i).Activated:Connect(function()
        if entry.does == "page" then page.Text = entry.says or ""
        elseif entry.does == "bag" then bag()
        elseif entry.does == "link" then
            pressed:FireServer(i)
            open(false)
        else quiet(entry.does) end
    end)
end
