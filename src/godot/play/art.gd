extends RefCounted
# Colours, places and figures. Everything here is drawn from shapes; there are no picture files.

const FIGURES := preload("looks.gd").FIGURES
const INK := Color("1f2540")
const PAPER := Color("fff6e4")
const GOLD := Color("ffd35f")
const TINT := {
	"red": Color("f0525a"), "orange": Color("ff9647"), "yellow": Color("ffdc5c"), "green": Color("63c96b"), "teal": Color("2ad4b7"),
	"blue": Color("4a7fe0"), "purple": Color("9a6be0"), "pink": Color("ff8fb8"), "brown": Color("a5673f"), "grey": Color("9aa5bd"),
	"white": Color("fdf9f0"), "black": Color("3d4260"), "gold": Color("ffc53d"), "skin": Color("f6c79a"), "sky": Color("8fd6f5"), "ink": Color("1f2540")}
# sky above, sky below, far, near, top of the ground, ground, ground in the shade, what stands far away
const PLACES := {
	"meadow": ["8fd8f2", "e8f8e0", "9fd6a0", "71bd7f", "8ee06b", "8a5a3c", "6d4430", "hills"],
	"farm": ["9adcf5", "fdf0cf", "c6dd8a", "8cc26a", "9ee06b", "9a6240", "774a32", "hills"],
	"garden": ["a5e3f0", "f4fbdc", "a9dba0", "78c07c", "93e075", "8c5f45", "6d4636", "trees"],
	"forest": ["7cc9c4", "d9f0c8", "6fae8a", "46836b", "7ccb62", "70503f", "533a31", "trees"],
	"sunset": ["ff9f7a", "ffe0a3", "db7366", "8d5267", "ffce88", "b56857", "6b3f52", "peaks"],
	"desert": ["ffc27a", "fff0c4", "eaa86a", "c97f55", "ffdf95", "d99a5b", "b0713f", "peaks"],
	"night": ["1c2350", "4a4a8a", "343a74", "262b5b", "7f8fe0", "3b3f78", "2a2d5c", "hills"],
	"space": ["14183a", "35265f", "4a3b80", "2c2a5c", "b7a6ff", "5a4d8f", "3c3568", "planets"],
	"snow": ["a9d8f2", "f4fbff", "cfe6f5", "a5cbe4", "ffffff", "8fb6d6", "6b93b8", "peaks"],
	"sea": ["2f8fc4", "7fdcd8", "2b7cab", "1f618f", "f5dfa0", "c9a26a", "9c7848", "waves"],
	"lake": ["9ed8ea", "dff4f0", "8fbfc4", "5f9aa8", "f0dba4", "a07a55", "7a5a40", "hills"],
	"cave": ["2d2a4a", "51406b", "443862", "332b50", "a88bd8", "5b4a78", "41355c", "stalactites"],
	"candy": ["ffc2df", "fff0f5", "ffa3cb", "e583b8", "fff0b8", "f58fb0", "c9628c", "hills"],
	"city": ["8db7ea", "ffe3cf", "8a92c4", "5d6399", "cfd6e6", "6b7192", "4c5175", "houses"],
	"neon": ["150f33", "5b1f6e", "2f2a78", "1d1748", "35e0d0", "2b2360", "ff4fa8", "houses"],
	"kitchen": ["ffe3b8", "fff6e4", "f0c08c", "d99e6c", "fdf3df", "c98a5a", "a0683f", "shelves"],
	"school": ["ffe9c2", "fff8e6", "8fb8d8", "5f8fc0", "f6e3bf", "b98a5e", "8d6644", "lockers"],
	"castle": ["8c8fd0", "ffd9c4", "7d77ad", "574f85", "c9cfe0", "767c9c", "555a7c", "towers"],
	"sky": ["7cc4f5", "e6f6ff", "c4e6fb", "a6d6f5", "ffffff", "b9cfe8", "93aece", "clouds"],
	"volcano": ["5a2440", "f07a4a", "7d2f45", "52203a", "ff9a4d", "573049", "3d2036", "peaks"],
	"haunted": ["2a2348", "7a5490", "453668", "2f2750", "9fc07a", "4c3f66", "362d4d", "towers"]}

static var kept := {}

static func shade(place: String, i: int) -> Color:
	return Color(PLACES[place][i])

static func paint(word: String) -> Color:
	return TINT.get(word, TINT.teal)

static func _blob(x: float, y: float, rx: float, ry: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in 24:
		out.append(Vector2(x + rx * cos(i * TAU / 24), y + ry * sin(i * TAU / 24)))
	return out

static func _box(x: float, y: float, w: float, h: float, grow := 0.0) -> PackedVector2Array:
	var r := Rect2(x, y, w, h).abs().grow(grow)
	var b := minf(.13 + grow, minf(r.size.x, r.size.y) * .3)
	var a := r.position
	var e := r.end
	return PackedVector2Array([Vector2(a.x + b, a.y), Vector2(e.x - b, a.y), Vector2(e.x, a.y + b), Vector2(e.x, e.y - b),
		Vector2(e.x - b, e.y), Vector2(a.x + b, e.y), Vector2(a.x, e.y - b), Vector2(a.x, a.y + b)])

static func _bar(x: float, y: float, p: float, q: float, w: float) -> PackedVector2Array:
	var a := Vector2(x, y)
	var b := Vector2(p, q)
	var along := (b - a).normalized() * w * .35
	var side := along.orthogonal().normalized() * w * .5
	return PackedVector2Array([a - along + side * .6, a + side, b + side, b + along + side * .6, b + along - side * .6, b - side, a - side, a - along - side * .6])

static func parts(which: String, tint: String, grow: float) -> Array:
	# Each: the shape, the same a little bigger for the outline, colour, motion, what it was made of
	var name := "%s %s %.2f" % [which, tint, grow]
	if kept.has(name):
		return kept[name]
	var main := paint(tint)
	var out := []
	for row in FIGURES.get(which, FIGURES.star).split(";"):
		var w: PackedStringArray = row.strip_edges().split(" ", false)
		var move := ""
		if w[-1].begins_with("@"):
			move = w[-1]
			w.remove_at(w.size() - 1)
		var word := w[-1]
		var shade_of := main if word == "1" else main.darkened(.24) if word == "2" else main.lerp(Color.WHITE, .55) if word == "3" else paint(word)
		var n := []
		var shape := PackedVector2Array()
		var wide := PackedVector2Array()
		if w[0] == "p":
			for i in range(1, w.size() - 1):
				var xy := w[i].split(",")
				shape.append(Vector2(float(xy[0]), float(xy[1])))
			var more := Geometry2D.offset_polygon(shape, grow, Geometry2D.JOIN_MITER)
			wide = more[0] if more.size() else shape
		else:
			for i in range(1, w.size() - 1):
				n.append(float(w[i]))
			match w[0]:
				"c":
					shape = _blob(n[0], n[1], n[2], n[2])
					wide = _blob(n[0], n[1], n[2] + grow, n[2] + grow)
				"e":
					shape = _blob(n[0], n[1], n[2], n[3])
					wide = _blob(n[0], n[1], n[2] + grow, n[3] + grow)
				"r":
					shape = _box(n[0], n[1], n[2], n[3])
					wide = _box(n[0], n[1], n[2], n[3], grow)
				"l":
					shape = _bar(n[0], n[1], n[2], n[3], n[4])
					wide = _bar(n[0], n[1], n[2], n[3], n[4] + 2 * grow)
		if Geometry2D.triangulate_polygon(shape).is_empty():
			continue
		if Geometry2D.triangulate_polygon(wide).is_empty():
			wide = shape
		out.append([shape, wide, shade_of, move, w[0], n])
	kept[name] = out
	return out

static func figure(on: CanvasItem, look: String, tint: String, at: Vector2, size: float, time := 0.0, stride := 0.0, face := 1.0, turn := 0.0, flash := 0.0):
	var base := Transform2D(turn, Vector2(face * size, size), 0, at)
	var rows := parts(look, tint, snappedf(clampf(2.6 / size, .03, .2), .01))
	for ring in [true, false]:
		for row in rows:
			var local := base
			match row[3]:
				"@a": local = base * Transform2D(0, Vector2(sin(stride) * .16, -maxf(0, cos(stride)) * .1 if stride else 0.0))
				"@b": local = base * Transform2D(0, Vector2(-sin(stride) * .16, -maxf(0, -cos(stride)) * .1 if stride else 0.0))
				"@w": local = base * Transform2D(0, Vector2(1, .72 + .38 * sin(time * 15)), 0, Vector2(0, .06 * sin(time * 15)))
				"@t": local = base * Transform2D(.1 * sin(time * 6), Vector2.ZERO)
			on.draw_set_transform_matrix(local)
			on.draw_colored_polygon(row[1] if ring else row[0], INK if ring else row[2].lerp(Color.WHITE, flash))
	on.draw_set_transform_matrix(Transform2D.IDENTITY)

static func hero(on: CanvasItem, who: Dictionary, at: Vector2, size: float, time := 0.0, stride := 0.0, face := 1.0, turn := 0.0):
	# The hero with what he holds, wears, rides on or sits in
	var more: Dictionary = who.get("with", {})
	var how: String = more.get("how", "")
	if how == "rides":
		figure(on, more.look, more.tint, at + Vector2(0, size * .6), size * .95, time, stride, face, turn)
		at.y -= size * .55
		stride = 0
	figure(on, who.get("look", "person"), who.get("tint", "teal"), at, size, time, stride, face, turn)
	match how:
		"wears": figure(on, more.look, more.tint, at + Vector2(face * size * .1, -size * 1.0), size * .42, time, 0, face)
		"holds":
			var above: bool = more.look in ["umbrella", "balloon"]
			figure(on, more.look, more.tint, at + (Vector2(face * size * .25, -size * 1.2) if above else Vector2(face * size * .85, 0)), size * (.95 if above else .58), time, 0, face)
		"inside":
			var wide := size * 1.45
			on.draw_circle(at, wide, Color(.7, .9, 1, .3))
			on.draw_arc(at, wide, 0, TAU, 40, INK, 3)
			for i in 3:
				var roll := (at.x + at.y) / wide + i * TAU / 3
				on.draw_arc(at, wide * .8, roll, roll + .7, 8, Color(1, 1, 1, .8), 4)

static func words(on: CanvasItem, text: String, at: Vector2, size := 20, color := PAPER, width := -1.0, ring := 0):
	var side := HORIZONTAL_ALIGNMENT_CENTER if width > 0 else HORIZONTAL_ALIGNMENT_LEFT
	if ring:
		on.draw_string_outline(ThemeDB.fallback_font, at, text, side, width, size, ring, INK)
	on.draw_string(ThemeDB.fallback_font, at, text, side, width, size, color)

static func plate(on: CanvasItem, r: Rect2, color: Color, corner := 10, line := 3, edge := INK):
	var box := StyleBoxFlat.new()
	box.bg_color = color
	box.set_corner_radius_all(corner)
	box.set_border_width_all(line)
	box.border_color = edge
	on.draw_style_box(box, r)
