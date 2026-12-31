extends Node2D
# The place far behind the game. It moves a little slower than the game does.
const Art := preload("art.gd")
var game
var shift := Vector2.ZERO
var time := 0.0

func _ready():
	game = get_parent().get_parent()

func _process(delta):
	time += delta
	queue_redraw()

func _draw():
	var place: String = game.theme
	var top := Art.shade(place, 0)
	var low := Art.shade(place, 1)
	draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(960, 0), Vector2(960, 540), Vector2(0, 540)]), PackedColorArray([top, top, low, low]))
	var kind: String = Art.PLACES[place][7]
	if place in ["night", "space", "haunted", "neon"]:
		for i in 60:
			var glow := .55 + .45 * sin(time * 2 + i)
			draw_circle(Vector2((i * 167) % 960, (i * 89) % 400), 1.2 + i % 2, Color(1, 1, .9, glow))
	elif game.options.get("weather") in ["rain", "storm"]:
		draw_rect(Rect2(0, 0, 960, 540), Color(.42, .48, .6, .45))
		for i in 9:
			_cloud(Vector2(fposmod(i * 153 + time * 9 - shift.x * .05, 1160) - 100, 62 + (i * 67) % 60), 40 + 7 * (i % 3), Color(.45, .5, .62, .85))
	elif not kind in ["shelves", "lockers", "stalactites", "waves"]:
		draw_circle(Vector2(742, 118), 62, Color(1, 1, 1, .18))
		draw_circle(Vector2(742, 118), 46, Color("fff3c9"))
		for i in 5:
			_cloud(Vector2(fposmod(i * 263 + 40 + time * 5 - shift.x * .05, 1160) - 100, 70 + (i * 67) % 130), 24 + 7 * (i % 3), Color(1, 1, 1, .55))
	for row in 2:
		var color := Art.shade(place, 2 + row)
		var x0: float = -shift.x * (.12 + .14 * row)
		var drop: float = -shift.y * (.06 + .06 * row)
		var ground := 400.0 + 70 * row + clampf(drop, -60, 90)
		match kind:
			"hills", "clouds":
				for i in 8:
					var x := _wrap(x0, i, 190, row)
					if kind == "clouds":
						_cloud(Vector2(x, ground - 60 + (i * 37) % 80), 58 + 16 * (i % 3), color)
					else:
						draw_circle(Vector2(x, ground + 150), 200 + 24 * (i % 3), color)
			"peaks", "waves":
				for i in 9:
					var x := _wrap(x0, i, 170, row)
					var h := 150 + (i * 53 + row * 41) % 110 - 40 * row
					if kind == "waves":
						h = int(50 + 10 * sin(time + i))
					draw_colored_polygon(PackedVector2Array([Vector2(x - 150, 560), Vector2(x - 26, ground - h), Vector2(x + 26, ground - h), Vector2(x + 150, 560)]), color)
					if place == "snow":
						draw_colored_polygon(PackedVector2Array([Vector2(x - 47, ground - h + 40), Vector2(x - 26, ground - h), Vector2(x + 26, ground - h), Vector2(x + 47, ground - h + 40), Vector2(x, ground - h + 26)]), Color.WHITE)
			"trees":
				for i in 12:
					var x := _wrap(x0, i, 120, row)
					var h := 120 + (i * 47 + row * 31) % 90
					draw_rect(Rect2(x - 7, ground - h * .4, 14, 400), color.darkened(.15))
					for k in 3:
						draw_colored_polygon(PackedVector2Array([Vector2(x - 62 + 13 * k, ground - h * (.2 + .27 * k)), Vector2(x, ground - h * (.62 + .27 * k)), Vector2(x + 62 - 13 * k, ground - h * (.2 + .27 * k))]), color)
			"houses", "towers":
				for i in 12:
					var x := _wrap(x0, i, 118, row)
					var h := 110 + (i * 71 + row * 37) % 150 - 40 * row
					var w := 92 if kind == "houses" else 58
					draw_rect(Rect2(x, ground - h, w, 600), color)
					if kind == "towers":
						draw_colored_polygon(PackedVector2Array([Vector2(x - 9, ground - h), Vector2(x + w / 2.0, ground - h - 56), Vector2(x + w + 9, ground - h)]), color.darkened(.12))
					for k in 8:
						draw_rect(Rect2(x + 14 + (k % 2) * (w - 42), ground - h + 18 + 36 * (k >> 1), 13, 17), color.lightened(.3) if (i + k) % 3 else Color("ffe9a0"))
			"lockers":
				# A school hallway: windows above, a long row of lockers with a classroom door now and then
				if row == 0:
					for i in 5:
						var x := _wrap(x0, i, 250, row)
						draw_rect(Rect2(x, 96, 150, 108), Color("bfe6f7"))
						draw_rect(Rect2(x + 71, 96, 8, 108), Color.WHITE)
						draw_rect(Rect2(x, 146, 150, 8), Color.WHITE)
				else:
					for i in 11:
						var x := _wrap(x0, i, 98, row)
						if i % 5 == 4:
							draw_rect(Rect2(x, 236, 92, 304), Color("a5673f"))
							draw_rect(Rect2(x + 24, 260, 44, 60), Color("dff4ff"))
							draw_circle(Vector2(x + 78, 400), 6, Color("ffc53d"))
							continue
						for k in 2:
							var at := Vector2(x + 48 * k, 250)
							draw_rect(Rect2(at, Vector2(45, 290)), color.lightened(.1 * k))
							for j in 3:
								draw_rect(Rect2(at + Vector2(10, 20 + 10 * j), Vector2(25, 4)), color.darkened(.25))
							draw_rect(Rect2(at + Vector2(34, 130), Vector2(5, 20)), color.darkened(.35))
			"shelves":
				for i in 7:
					var x := _wrap(x0, i, 240, row)
					var y := 170 + 130 * row
					draw_rect(Rect2(x, y, 200, 12), color)
					for k in 4:
						draw_rect(Rect2(x + 16 + 46 * k, y - 34 - (k * 17 + i * 11) % 26, 28, 34 + (k * 17 + i * 11) % 26), color.lightened(.12 + .1 * (k % 2)))
			"planets":
				for i in 3:
					var x := _wrap(x0, i, 460, row)
					var y := 130 + (i * 151 + row * 97) % 280
					draw_circle(Vector2(x, y), 40 + 18 * ((i + row) % 3), color)
					draw_circle(Vector2(x - 12, y - 10), 11, color.lightened(.14))
					draw_line(Vector2(x - 86, y + 14), Vector2(x + 86, y - 14), color.lightened(.25), 4)
			"stalactites":
				for i in 14:
					var x := _wrap(x0, i, 98, row)
					var h := 60 + (i * 43 + row * 29) % 110
					draw_colored_polygon(PackedVector2Array([Vector2(x - 38, 0), Vector2(x, h + 40 * row), Vector2(x + 38, 0)]), color)
					draw_colored_polygon(PackedVector2Array([Vector2(x + 10, 540), Vector2(x + 50, 540 - h * .8), Vector2(x + 90, 540)]), color)
	if place == "snow":
		for i in 50:
			draw_circle(Vector2(fposmod(i * 131 + sin(time + i) * 20 - shift.x * .3, 960), fposmod(i * 73 + time * (30 + i % 20), 540)), 2 + i % 2, Color(1, 1, 1, .8))

func _wrap(x0: float, i: int, gap: float, row: int) -> float:
	var span := gap * 9 if gap > 150 else gap * 12
	return fposmod(x0 + i * gap + row * gap * .5 + 200, span) - 200

func _cloud(at: Vector2, r: float, color: Color):
	draw_circle(at, r, color)
	draw_circle(at + Vector2(r, r * .3), r * .75, color)
	draw_circle(at + Vector2(-r, r * .3), r * .7, color)
