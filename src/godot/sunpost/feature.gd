extends Node2D
# A reusable field scene. Its parent owns the rules for this level and handles its signals.
signal touched(block)
signal activated(block)
@export var kind := ""
var game
var ready_to_use := false
var used := false

func follow(run, point: Vector2):
	game = run
	position = point
	queue_redraw()

func step(point: Vector2):
	position = point
	if not visible:
		return
	var nearby: bool = game.near(position)
	match kind:
		"Guide", "Shop":
			ready_to_use = absf(game.hero.position.x - position.x) < 76 and absf(game.hero.position.y - position.y) < 58
			if ready_to_use and game.use_item:
				activated.emit(self)
		"Exit", "Door":
			if nearby and game.collected == game.coins:
				touched.emit(self)
		"Checkpoint":
			if game.hero.is_on_floor() and absf(game.hero.position.x - position.x - 62) < 62:
				touched.emit(self)
		_:
			if nearby:
				touched.emit(self)
	queue_redraw()

func _draw():
	if not game:
		return
	var ink := Color("232a3e")
	var gold := Color("ffd35f")
	match kind:
		"Checkpoint", "Exit":
			var shade := Color("1fe5bd") if used else Color.WHITE
			if kind == "Exit":
				shade = gold if game.collected == game.coins else Color("775666")
			game.flag_on(self, Vector2(0, 19), shade)
		"Door":
			draw_rect(Rect2(-27, -55, 54, 74), gold)
			draw_rect(Rect2(-21, -49, 42, 68), ink)
			if game.collected < game.coins:
				draw_rect(Rect2(-19, -47, 38, 66), Color("a65b45"))
				draw_circle(Vector2(11, -11), 4, gold)
		"Spikes":
			for i in [-1, 0, 1]:
				var a := Vector2(i * 14, 10)
				draw_colored_polygon(PackedVector2Array([a + Vector2(-7, 0), a - Vector2(0, 26), a + Vector2(7, 0)]), Color("dc2339"))
		"Guide", "Shop":
			var talk := kind == "Guide"
			draw_rect(Rect2(-20, -19, 40, 38), ink)
			draw_circle(Vector2(0, -18), 14, Color("ffcf92") if talk else gold)
			draw_line(Vector2(-17, -25), Vector2(17, -25), ink, 6)
			var label := "E   Talk" if talk else "E   Buy life  ·  %d" % game.price
			if used:
				label = "Good luck!" if talk else "Life +1"
			elif not ready_to_use:
				label = kind
			draw_rect(Rect2(-69, -82, 138, 32), ink)
			draw_string(ThemeDB.fallback_font, Vector2(-69, -60), label, HORIZONTAL_ALIGNMENT_CENTER, 138, 16, gold)
		_:
			game.treasure(self, Vector2(0, 4 * sin(game.elapsed * 5)))
