extends "board.gd"
# A long one that grows with everything it eats.
@export var food := {"name": "apple", "look": "apple", "tint": "red"}
@export var need := 10
@export var faster := 5
@export var rocks := 0
const COLS := 20
const ROWS := 9
var body := []
var way := Vector2i.RIGHT
var want := Vector2i.RIGHT
var meal := Vector2i.ZERO
var stones := []
var beat_in := 0.0

func setup(index: int):
	body = [Vector2i(4, 4), Vector2i(3, 4), Vector2i(2, 4)]
	way = Vector2i.RIGHT
	want = way
	stones.clear()
	while stones.size() < rocks + (index * 2 if rocks else 0):
		var c := Vector2i(dice.randi_range(1, COLS - 2), dice.randi_range(0, ROWS - 1))
		if c.y != 4 and not stones.any(func(s): return (s - c).length() < 2.3):
			stones.append(c)
	game.need = need
	beat_in = .4
	feed()

func feed():
	while true:
		meal = Vector2i(dice.randi_range(0, COLS - 1), dice.randi_range(0, ROWS - 1))
		if not body.has(meal) and not stones.has(meal):
			break

func hint() -> String:
	return "Arrows turn"

func tile(c) -> Vector2:
	return Vector2(24, 92) + Vector2(c) * 48

func open(c: Vector2i) -> bool:
	return Rect2i(0, 0, COLS, ROWS).has_point(c) and not stones.has(c) and not body.slice(0, -1).has(c)

func tick(delta: float):
	for pair in [[[KEY_LEFT, KEY_A], Vector2i.LEFT], [[KEY_RIGHT, KEY_D], Vector2i.RIGHT], [[KEY_UP, KEY_W], Vector2i.UP], [[KEY_DOWN, KEY_S], Vector2i.DOWN]]:
		if game.hit_key(pair[0]) and pair[1] != -way:
			want = pair[1]
	beat_in -= delta * game.pace
	if beat_in > 0:
		return
	beat_in = maxf(.075, .17 - .014 * (game.got / maxi(1, faster)))
	way = want
	var next: Vector2i = body[0] + way
	if not open(next):
		var what := "wall" if not Rect2i(0, 0, COLS, ROWS).has_point(next) else "rock" if stones.has(next) else "tail"
		if game.hurt(what) and game.state == "play":
			body = [Vector2i(4, 4), Vector2i(3, 4), Vector2i(2, 4)]
			way = Vector2i.RIGHT
			want = way
		return
	body.push_front(next)
	hero = tile(next)
	if next == meal:
		game.take(food.name, 1, tile(next))
		if game.got >= game.need:
			game.done()
			return
		if faster and game.got % faster == 0:
			game.tell("faster")
		feed()
	else:
		body.pop_back()

func _draw():
	if not game:
		return
	draw_rect(Rect2(0, 64, 960, 440), Art.shade(game.theme, 4).darkened(.12))
	for i in COLS:
		for k in ROWS:
			if (i + k) % 2:
				draw_rect(Rect2(tile(Vector2i(i, k)) - Vector2(24, 24), Vector2(48, 48)), Color(1, 1, 1, .08))
	for s in stones:
		Art.figure(self, "rock", "grey", tile(s), 22)
	Art.figure(self, food.look, food.tint, tile(meal), 18, game.clock)
	var color := Art.paint(game.hero.get("tint", "green"))
	for pass_ in 2:
		for i in range(body.size() - 1, -1, -1):
			var r := maxf(12, 20 - i * .4)
			if i + 1 < body.size():
				draw_line(tile(body[i]), tile(body[i + 1]), Art.INK if pass_ == 0 else color.darkened(.1 * (i % 2)), (r + (3 if pass_ == 0 else 0)) * 2)
			draw_circle(tile(body[i]), r + (3 if pass_ == 0 else 0), Art.INK if pass_ == 0 else color.darkened(.1 * (i % 2)))
	if game.hero.get("look") == "snake":
		var head := tile(body[0])
		for side in [-1, 1]:
			var e: Vector2 = head + Vector2(way) * 7 + Vector2(way).orthogonal() * side * 8
			draw_circle(e, 5, Color.WHITE)
			draw_circle(e + Vector2(way) * 2, 2.6, Art.INK)
	else:
		Art.figure(self, game.hero.get("look", "star"), game.hero.get("tint", "green"), tile(body[0]), 25, game.clock, game.clock * 9, -1.0 if way.x < 0 else 1.0)
