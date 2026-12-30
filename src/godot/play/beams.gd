extends "board.gd"
# Turn the mirrors until the light reaches its goal.
@export var target := {"name": "nest", "look": "nest", "tint": "brown"}
@export var source := {"name": "sun", "look": "sunflower", "tint": "gold"}
## Each level: "start row|column,row,turn;..." made so that the light can arrive
@export var maps: PackedStringArray
## For the hint: how the mirrors have to stand, "column,row,turn;..."
@export var answers: PackedStringArray
const COLS := 11
const ROWS := 6
const TILE := 70.0
var mirrors := {}
var from := 0
var goal := Vector2i.ZERO
var light := []
var turns := 0
var chosen := 0
var won_in := -1.0

func setup(index: int):
	hearts = false
	mirrors.clear()
	turns = 0
	chosen = 0
	won_in = -1
	var parts := maps[index % maps.size()].split("|")
	from = int(parts[0])
	var g := parts[1].split(",")
	goal = Vector2i(int(g[0]), int(g[1]))
	for m in parts[2].split(";"):
		var n := m.split(",")
		mirrors[Vector2i(int(n[0]), int(n[1]))] = int(n[2])
	trace()

func hint() -> String:
	return "Click a mirror to turn it, or arrows and Space"

func left_over() -> int:
	return mirrors.size() + 6 - turns

func counters() -> Array:
	return ["Moves left %d" % maxi(0, left_over())] if game.options.get("limit") else ["Turns %d" % turns]

func help():
	for part in answers[game.level % answers.size()].split(";"):
		var n := part.split(",")
		var c := Vector2i(int(n[0]), int(n[1]))
		if mirrors[c] != int(n[2]):
			chosen = mirrors.keys().find(c)
			game.toast("Turn the marked mirror")
			return

func at(c: Vector2i) -> Vector2:
	return Vector2(480 - COLS * TILE / 2 + TILE / 2, 76 + TILE / 2) + Vector2(c) * TILE

func path(with: Dictionary) -> Array:
	var c := Vector2i(-1, from)
	var way := Vector2i.RIGHT
	var out := [c]
	for i in 60:
		c += way
		out.append(c)
		if c == goal or not Rect2i(0, 0, COLS, ROWS).has_point(c):
			break
		if with.has(c):
			way = Vector2i(-way.y, -way.x) if with[c] == 0 else Vector2i(way.y, way.x)
	return out

func trace():
	light = path(mirrors)

func tick(delta: float):
	if won_in > 0:
		won_in -= delta
		if won_in <= 0:
			game.add(maxi(5, 40 - turns))
			game.tell("solved")
			game.done()
		return
	var spots := mirrors.keys()
	for pair in [[KEY_LEFT, -1], [KEY_RIGHT, 1], [KEY_UP, -1], [KEY_DOWN, 1]]:
		if game.hit_key([pair[0]]):
			chosen = posmod(chosen + pair[1], spots.size())
	var pick := chosen if game.hit_key([KEY_SPACE, KEY_ENTER]) else -1
	if game.clicked:
		for i in spots.size():
			if at(spots[i]).distance_to(game.mouse) < TILE * .5:
				pick = i
	if pick < 0:
		return
	chosen = pick
	mirrors[spots[pick]] = 1 - mirrors[spots[pick]]
	turns += 1
	game.sound.play("tick")
	game.tell("turn")
	trace()
	if light[-1] == goal:
		won_in = .9
		game.sound.play("open")
		game.burst(at(goal), "gold", 24)

func _draw():
	if not game or light.is_empty():
		return
	Art.plate(self, Rect2(at(Vector2i.ZERO) - Vector2.ONE * (TILE / 2 + 6), Vector2(COLS, ROWS) * TILE + Vector2(12, 12)), Color(Art.INK, .86), 14, 0)
	for y in ROWS:
		for x in COLS:
			if (x + y) % 2:
				draw_rect(Rect2(at(Vector2i(x, y)) - Vector2.ONE * TILE / 2, Vector2.ONE * TILE), Color(1, 1, 1, .04))
	for wide in [16.0, 6.0]:
		for i in light.size() - 1:
			draw_line(at(light[i]), at(light[i + 1]), Color(1, .87, .4, .3) if wide > 9 else Color("fff3b0"), wide)
	Art.figure(self, source.look, source.tint, at(Vector2i(-1, from)) + Vector2(4, 0), 27, game.clock)
	Art.figure(self, target.look, target.tint, at(goal), 29, game.clock)
	var i := 0
	for c in mirrors:
		var p := at(c)
		draw_circle(p, 29, Color("3c4a80"))
		if i == chosen:
			draw_arc(p, 30, 0, TAU, 30, Art.GOLD, 3)
		var side := Vector2(22, -22) if mirrors[c] == 0 else Vector2(22, 22)
		draw_line(p - side, p + side, Art.INK, 13)
		draw_line(p - side, p + side, Color("cfeefc"), 8)
		i += 1
	player(0.01)
	Art.figure(self, game.hero.get("look", "owl"), game.hero.get("tint", "brown"), Vector2(912, 462), 30, game.clock)
