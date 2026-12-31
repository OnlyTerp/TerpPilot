extends "board.gd"
# They look out for a moment. Hit the right ones, leave the others alone.
@export var good := {"name": "mole", "look": "mouse", "tint": "brown"}
@export var bad := {}
@export var need := 15
@export var stay := 1.15
var holes := []
var next_in := 0.0
var shown := 0

func setup(_index: int):
	holes.clear()
	for i in 9:
		holes.append({"at": Vector2(210 + 270 * (i % 3), 180 + 138 * floori(i / 3.0)), "up": 0.0, "kind": "", "hit": 0.0})
	game.need = need
	next_in = .5
	shown = 0

func hint() -> String:
	return "Click them, or press 1 to 9"

func tick(delta: float):
	next_in -= delta * game.pace
	if next_in <= 0:
		next_in = .62
		var free := holes.filter(func(h): return h.up <= 0)
		if free:
			var h: Dictionary = free[dice.randi_range(0, free.size() - 1)]
			shown += 1
			h.up = stay / game.pace
			h.kind = "bad" if bad and shown % 4 == 0 else "good"
			h.hit = 0.0
	for i in 9:
		var h: Dictionary = holes[i]
		if h.up <= 0:
			continue
		h.up -= delta
		if h.hit > 0:
			continue
		if h.up <= 0 and h.kind == "good" and game.options.get("strict"):
			game.hurt("one that got away")
		if game.clicked and game.mouse.distance_to(h.at - Vector2(0, 18)) < 62 or game.hit_key([KEY_1 + i]):
			h.hit = 1
			h.up = .22
			if h.kind == "bad":
				game.hurt(bad.name)
			else:
				game.beat(good.name, 1, h.at - Vector2(0, 30), good.tint)
				game.got += 1
				if game.got >= game.need:
					game.done()
			if game.state != "play":
				return

func _draw():
	if not game:
		return
	draw_rect(FIELD, Art.shade(game.theme, 4))
	for i in 40:
		draw_circle(Vector2((i * 173) % 960, 74 + (i * 97) % 420), 4, Art.shade(game.theme, 4).darkened(.13))
	for i in holes.size():
		var h: Dictionary = holes[i]
		draw_set_transform(h.at + Vector2(0, 34), 0, Vector2(1, .4))
		draw_circle(Vector2.ZERO, 74, Art.INK)
		draw_circle(Vector2(0, 5), 66, Art.shade(game.theme, 6))
		draw_set_transform(Vector2.ZERO)
		if h.up > 0:
			var kind: Dictionary = bad if h.kind == "bad" else good
			var rise := minf(1, minf(h.up * 9, 1))
			Art.figure(self, kind.look, kind.tint, h.at + Vector2(0, 40 - 44 * rise), 42 * (.6 + .4 * rise), game.clock, 0, 1, 0.0, h.hit * .8)
		Art.words(self, str(i + 1), h.at + Vector2(-86, 44), 16, Color(Art.INK, .6))
