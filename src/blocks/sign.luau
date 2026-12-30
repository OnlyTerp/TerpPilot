-- sign | a sign or note to read: rules, controls, a price, a door code, an arrow that points the way
-- has | look
-- style | board post wall arrow note | board | post = small on a pole, wall = flat to hang on something, note = a small paper
-- text | text | Welcome | what it says. \n begins a new line
=== build
local heart
if STYLE == "board" then
    heart = part("Board", v3(11, 6.5, .6), v3(0, 6, 0), INK, "WoodPlanks")
    part("Frame", v3(12, 7.5, .4), v3(0, 6, -.2), COLOR, "Wood")
    for _, x in {-4.6, 4.6} do part("Leg", v3(.8, 6, .8), v3(x, 3, -.5), WOOD, "Wood") end
elseif STYLE == "wall" then heart = part("Board", v3(8, 3, .3), v3(0, 7, 0), INK, "WoodPlanks") part("Frame", v3(8.6, 3.6, .2), v3(0, 7, -.1), COLOR, "Wood")
elseif STYLE == "note" then heart = part("Paper", v3(2.6, 3.2, .1), v3(0, 4, 0), CREAM, "SmoothPlastic") part("Stand", v3(3, 2.4, 1), v3(0, 1.2, -.2), COLOR, "Wood") part("Pin", v3(.3, .3, .2), v3(0, 5.3, .1), rgb(220, 60, 60), "Neon")
else
    part("Pole", v3(.7, 7, .7), v3(0, 3.5, -.4), WOOD, "Wood")
    heart = part("Board", v3(6, 2.4, .4), v3(0, 6, 0), INK, "WoodPlanks")
    part("Frame", v3(6.6, 3, .3), v3(0, 6, -.15), COLOR, "Wood")
    if STYLE == "arrow" then
        for _, y in {-1, 1} do make("Part", block, {Name = "Tip", Size = v3(3, .6, .5), CFrame = cf(4.2, 6 + y * .75, .1) * CFrame.Angles(0, 0, math.rad(-y * 40)), Color = COLOR, Material = "Neon"}) end
    end
end
local face = make("SurfaceGui", heart, {Name = "Face", Face = "Back", CanvasSize = v2(heart.Size.X * 60, heart.Size.Y * 60), LightInfluence = 0})
make("UIPadding", face, {PaddingLeft = UDim.new(.05, 0), PaddingRight = UDim.new(.05, 0), PaddingTop = UDim.new(.06, 0), PaddingBottom = UDim.new(.06, 0)})
make("TextLabel", face, {Name = "Line", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, TextColor3 = if STYLE == "note" then INK else CREAM, Font = "GothamBold", TextScaled = true, TextWrapped = true, Text = TEXT})
finish(heart)
