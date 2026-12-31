extends Node2D
# Sparks, floating numbers, short notices, the dark and the flash. It never changes the game.
const Art := preload("art.gd")
var game
var sparks := []
var notes := []
var notice := ""
var notice_left := 0.0
var glare := Color(0, 0, 0, 0)
var time := 0.0
var dice := RandomNumberGenerator.new()

func _ready():
	game = get_parent().get_parent()

func clear():
	sparks.clear()
	notes.clear()
	notice_left = 0
	glare.a = 0

func burst(at: Vector2, color: Color, many: int):
	for i in mini(many, 60):
		var way := Vector2.from_angle(dice.randf() * TAU) * dice.randf_range(60, 230)
		sparks.append([at, way, dice.randf_range(.3, .7), color.lightened(dice.randf() * .4), dice.randf_range(3, 7)])
	if sparks.size() > 300:
		sparks = sparks.slice(-300)

func float_up(text: String, at: Vector2, color := Art.GOLD):
	notes.append([text, at - Vector2(0, 18), .9, color])

func toast(text: String):
	notice = text
	notice_left = 2.2

func flash(color: Color):
	glare = Color(color, minf(color.a, .55))

func _process(delta):
	time += delta
	for s in sparks:
		s[0] += s[1] * delta
		s[1] = s[1] * (1 - 2 * delta) + Vector2(0, 260 * delta)
		s[2] -= delta
	sparks = sparks.filter(func(s): return s[2] > 0)
	for n in notes:
		n[1].y -= 46 * delta
		n[2] -= delta
	notes = notes.filter(func(n): return n[2] > 0)
	notice_left = maxf(0, notice_left - delta)
	glare.a = maxf(0, glare.a - 2 * delta)
	queue_redraw()

func _weather(shift: Vector2):
	match str(game.options.get("weather", "")):
		"rain", "storm":
			draw_rect(Rect2(0, 0, 960, 540), Color(.12, .16, .34, .46 if game.view != "2d" and game.options.weather == "storm" else .2))
			for i in 110:
				var at := Vector2(fposmod(i * 137.5 - time * 90 + shift.x, 1000) - 20, fposmod(i * 71.3 + time * (640 + 40 * (i % 5)), 580) - 20)
				draw_line(at, at + Vector2(-4, 18), Color(.82, .93, 1, .55), 2)
			if game.options.weather == "storm" and fposmod(time, 6.0) < .14:
				draw_rect(Rect2(0, 0, 960, 540), Color(1, 1, 1, .4))
		"snow":
			for i in 70:
				draw_circle(Vector2(fposmod(i * 131 + sin(time + i) * 20 + shift.x, 980) - 10, fposmod(i * 73 + time * (40 + i % 30), 560) - 10), 2.5 + i % 3, Color(1, 1, 1, .9))
		"leaves":
			for i in 26:
				var at := Vector2(fposmod(i * 197 - time * (50 + i % 20) + shift.x, 1000) - 20, fposmod(i * 83 + time * 46, 580) - 20)
				draw_set_transform(at, time * 2 + i, Vector2(1, .55))
				draw_circle(Vector2.ZERO, 7, [Color("ff9647"), Color("ffc53d"), Color("d8643c")][i % 3])
			draw_set_transform(Vector2.ZERO)
		"steam", "smoke":
			for i in 22:
				var part := fposmod(time * (.09 + .01 * (i % 4)) + i * .137, 1.0)
				var at := Vector2(fposmod(i * 173 + 26 * sin(time + i) + shift.x, 1000) - 20, 540 - 460 * part)
				for k in 3:
					draw_circle(at + Vector2(13 * k - 13, 5 * absf(k - 1)), 12 + 16 * part, Color(Color.WHITE if game.options.weather == "steam" else Color("6b6f80"), .42 * (1 - part)))
		"bubbles":
			for i in 30:
				var at := Vector2(fposmod(i * 131 + 14 * sin(time * 2 + i) + shift.x, 980) - 10, 560 - fposmod(i * 83 + time * (40 + i % 30), 580))
				draw_circle(at, 6 + i % 7, Color(1, 1, 1, .2))
				draw_arc(at, 6 + i % 7, 0, TAU, 16, Color(1, 1, 1, .75), 2)
		"petals":
			for i in 30:
				draw_set_transform(Vector2(fposmod(i * 197 - time * (40 + i % 20) + shift.x, 1000) - 20, fposmod(i * 83 + time * 40, 580) - 20), time * 2 + i, Vector2(1, .5))
				draw_circle(Vector2.ZERO, 6, Color("ffb7d5"))
			draw_set_transform(Vector2.ZERO)
		"fireflies", "sparkles":
			for i in 30:
				var at := Vector2(fposmod(i * 193 + 40 * sin(time * .7 + i) + shift.x, 980) - 10, fposmod(i * 89, 500) + 26 * sin(time * .9 + 2 * i))
				var glow := .5 + .5 * sin(time * 3 + i * 2)
				draw_circle(at, 9, Color(1, .95, .5, .25 * glow))
				draw_circle(at, 3, Color(1, 1, .75, glow))
		"wind":
			for i in 14:
				var at := Vector2(fposmod(i * 211 + time * (420 + 30 * (i % 4)) + shift.x, 1200) - 160, 80 + (i * 97) % 400)
				draw_line(at, at + Vector2(90 + 10 * (i % 4), 0), Color(1, 1, 1, .4), 3)

func _draw():
	var shift: Vector2 = Vector2(480, 270) - game.camera.position if game.view == "2d" else Vector2.ZERO
	if game.dark > 0 and game.state != "title":
		var at: Vector2 = game.world.on_screen() if game.world.has_method("on_screen") else Vector2(480, 270)
		var beam: bool = game.options.has("beam")
		var look: float = snappedf(game.world.aim.angle(), TAU / 24) if beam else 0.0
		var hole := PackedVector2Array()
		for i in 25:
			hole.append(at + Vector2.from_angle(i * TAU / 24) * (170.0 if not beam else 430.0 if absf(angle_difference(i * TAU / 24, look)) < .3 else 74.0))
		for i in 24:
			var out0 := at + Vector2.from_angle(i * TAU / 24) * 1300
			var out1 := at + Vector2.from_angle((i + 1) * TAU / 24) * 1300
			draw_polygon(PackedVector2Array([hole[i], out0, out1, hole[i + 1]]), PackedColorArray([Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark)]))
			draw_polygon(PackedVector2Array([at, hole[i], hole[i + 1]]), PackedColorArray([Color(1, .85, .5, .1), Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark)]))
	if game.options.get("fog") and game.view == "2d" and game.state != "title":
		# Mist everywhere but around the hero. It gets thinner the further he comes, if that was asked for
		var at: Vector2 = game.world.on_screen() if game.world.has_method("on_screen") else Vector2(480, 270)
		var thick: float = .8 * game.mist()
		for i in 24:
			var a := Vector2.from_angle(i * TAU / 24)
			var b := Vector2.from_angle((i + 1) * TAU / 24)
			var full := Color(.9, .93, .97, thick)
			var none := Color(.9, .93, .97, 0)
			draw_polygon(PackedVector2Array([at + a * 90, at + a * 250, at + b * 250, at + b * 90]), PackedColorArray([none, full, full, none]))
			draw_polygon(PackedVector2Array([at + a * 250, at + a * 1300, at + b * 1300, at + b * 250]), PackedColorArray([full, full, full, full]))
	if game.night > 0 and game.state != "title":
		draw_rect(Rect2(0, 0, 960, 540), Color(.07, .08, .32, .55 * game.night))
	_weather(shift)
	for s in sparks:
		draw_circle(s[0] + shift, s[4] * minf(1, s[2] * 3), s[3])
	for n in notes:
		Art.words(self, n[0], n[1] + shift - Vector2(60, 0), 22, Color(n[3], minf(1, n[2] * 2)), 120, 6)
	if notice_left > 0 and game.state == "play":
		var width := minf(700, 60 + 14 * notice.length())
		var fade := minf(1, notice_left * 3)
		var top: float = game.world.get("notice_y") if game.world.get("notice_y") else 86.0
		Art.plate(self, Rect2(480 - width / 2, top, width, 44), Color(Art.INK, .9 * fade), 14, 0)
		Art.words(self, notice, Vector2(480 - width / 2, top + 29), 21, Color(Art.PAPER, fade), width)
	if glare.a > 0:
		draw_rect(Rect2(0, 0, 960, 540), glare)
