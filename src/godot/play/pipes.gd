extends "board.gd"
# Turn the pieces of pipe until the water runs from the tap to what is thirsty.
@export var source := {"name": "tap", "look": "can", "tint": "sky"}
@export var target := {"name": "garden", "look": "flower", "tint": "pink"}
## Each level: "first row,last row|cells|cells ...". A cell is a hex digit, its openings added up: 1 up, 2 right, 4 down, 8 left
@export var maps: PackedStringArray
## For the hint: the cells of the way as they have to stand, "column,row,digit;..."
@export var answers: PackedStringArray
const WAYS := [Vector2i.UP, Vector2i.RIGHT, Vector2i.DOWN, Vector2i.LEFT]
var cells := {}
var size := Vector2i.ZERO
var tile := 70.0
var from := 0
var to := 0
var wet := {}
var chosen := Vector2i.ZERO
var turns := 0
var won_in := -1.0

func setup(index: int):
	hearts = false
	cells.clear()
	turns = 0
	won_in = -1
	var rows := maps[index % maps.size()].split("|")
	from = int(rows[0].split(",")[0])
	to = int(rows[0].split(",")[1])
	size = Vector2i(rows[1].length(), rows.size() - 1)
	tile = minf(78, 424.0 / size.y)
	for y in size.y:
		for x in size.x:
			cells[Vector2i(x, y)] = rows[y + 1][x].hex_to_int()
	chosen = Vector2i(0, from)
	flow()

func hint() -> String:
	return "Click a pipe to turn it, or arrows and Space   ·   R again"

func left_over() -> int:
	return answers[game.level % answers.size()].count(";") * 4 + 10 - turns

func counters() -> Array:
	return ["Moves left %d" % maxi(0, left_over())] if game.options.get("limit") else ["Turns %d" % turns]

func help():
	for part in answers[game.level % answers.size()].split(";"):
		var n := part.split(",")
		var c := Vector2i(int(n[0]), int(n[1]))
		if cells[c] != n[2].hex_to_int():
			chosen = c
			game.toast("Turn the marked pipe")
			return

func at(c) -> Vector2:
	return Vector2(480, 286) + (Vector2(c) - Vector2(size - Vector2i.ONE) / 2.0) * tile

func flow():
	# Where the water gets to
	wet.clear()
	if not cells[Vector2i(0, from)] & 8:
		return
	var line := [Vector2i(0, from)]
	wet[line[0]] = true
	while line:
		var c: Vector2i = line.pop_back()
		for i in 4:
			var n: Vector2i = c + WAYS[i]
			if cells[c] & 1 << i and cells.has(n) and cells[n] & 1 << (i + 2) % 4 and not wet.has(n):
				wet[n] = true
				line.append(n)

func arrived() -> bool:
	var last := Vector2i(size.x - 1, to)
	return wet.has(last) and cells[last] & 2 != 0

func tick(delta: float):
	if won_in > 0:
		won_in -= delta
		if won_in <= 0:
			game.add(maxi(5, 60 - turns))
			game.tell("solved")
			game.done()
		return
	for pair in [[KEY_LEFT, Vector2i.LEFT], [KEY_RIGHT, Vector2i.RIGHT], [KEY_UP, Vector2i.UP], [KEY_DOWN, Vector2i.DOWN]]:
		if game.hit_key([pair[0]]):
			chosen = (chosen + pair[1]).clamp(Vector2i.ZERO, size - Vector2i.ONE)
	var turn: bool = game.hit_key([KEY_SPACE, KEY_ENTER])
	if game.clicked:
		for c in cells:
			if Rect2(at(c) - Vector2.ONE * tile / 2, Vector2.ONE * tile).has_point(game.mouse):
				chosen = c
				turn = true
	if not turn:
		return
	cells[chosen] = (cells[chosen] << 1 | cells[chosen] >> 3) & 15
	turns += 1
	game.sound.play("tick")
	game.tell("turn")
	flow()
	if arrived():
		won_in = 1.1
		game.sound.play("open")
		game.burst(at(Vector2i(size.x, to)), "sky", 30)

func _draw():
	if not game or cells.is_empty():
		return
	Art.plate(self, Rect2(at(Vector2i.ZERO) - Vector2.ONE * (tile / 2 + 8), Vector2(size) * tile + Vector2(16, 16)), Color(Art.INK, .88), 14, 0)
	var first := at(Vector2i(-1, from))
	var last := at(Vector2i(size.x, to))
	for ring in [[.5, Art.INK], [.36, Color("8fd6f5")]]:
		draw_line(first, at(Vector2i(0, from)) - Vector2(tile / 2, 0), ring[1], tile * ring[0])
		draw_line(last, at(Vector2i(size.x - 1, to)) + Vector2(tile / 2, 0), ring[1] if ring[1] == Art.INK or arrived() else Color("9aa5bd"), tile * ring[0])
	for c in cells:
		var p := at(c)
		draw_rect(Rect2(p - Vector2.ONE * (tile / 2 - 2), Vector2.ONE * (tile - 4)), Color("3c4a80") if c != chosen else Color("5468ae"))
		var water: bool = wet.has(c)
		for ring in [[.44, Art.INK], [.3, Color("8fd6f5") if water else Color("9aa5bd")]]:
			for i in 4:
				if cells[c] & 1 << i:
					draw_line(p, p + Vector2(WAYS[i]) * tile * .48, ring[1], tile * ring[0])
			draw_circle(p, tile * ring[0] * .56, ring[1])
		if water:
			draw_circle(p + Vector2(sin(game.clock * 5 + c.x), cos(game.clock * 4 + c.y)) * tile * .05, tile * .05, Color.WHITE)
	Art.figure(self, source.look, source.tint, first, tile * .44, game.clock)
	Art.figure(self, target.look, target.tint, last, tile * (.6 if arrived() else .44), game.clock)
	if from != size.y - 1 or tile * size.x < 700:
		Art.hero(self, game.hero, Vector2(56, 452), 30, game.clock)
