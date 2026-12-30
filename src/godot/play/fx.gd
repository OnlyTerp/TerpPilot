extends Node2D
# Sparks, floating numbers, short notices, the dark and the flash. It never changes the game.
const Art := preload("art.gd")
var game
var sparks := []
var notes := []
var notice := ""
var notice_left := 0.0
var glare := Color(0, 0, 0, 0)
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

func _draw():
	var shift: Vector2 = Vector2(480, 270) - game.camera.position if game.view == "2d" else Vector2.ZERO
	if game.dark > 0 and game.state != "title":
		var at: Vector2 = game.world.on_screen() if game.world.has_method("on_screen") else Vector2(480, 270)
		var hole := PackedVector2Array()
		var colors := PackedColorArray()
		for i in 25:
			hole.append(at + Vector2.from_angle(i * TAU / 24) * 170)
		for i in 24:
			var out0 := at + Vector2.from_angle(i * TAU / 24) * 1300
			var out1 := at + Vector2.from_angle((i + 1) * TAU / 24) * 1300
			draw_polygon(PackedVector2Array([hole[i], out0, out1, hole[i + 1]]), PackedColorArray([Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark)]))
			draw_polygon(PackedVector2Array([at, hole[i], hole[i + 1]]), PackedColorArray([Color(1, .85, .5, .1), Color(.05, .05, .16, game.dark), Color(.05, .05, .16, game.dark)]))
	if game.night > 0 and game.state != "title":
		draw_rect(Rect2(0, 0, 960, 540), Color(.07, .08, .32, .55 * game.night))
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
