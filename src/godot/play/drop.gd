extends "board.gd"
# Shapes of four fall into a well. Full rows disappear.
@export var need := 8
const COLS := 10
const ROWS := 16
const TILE := 26.0
const SHAPES := [[Vector2i(-1, 0), Vector2i(0, 0), Vector2i(1, 0), Vector2i(2, 0)], [Vector2i(0, 0), Vector2i(1, 0), Vector2i(0, 1), Vector2i(1, 1)], [Vector2i(-1, 0), Vector2i(0, 0), Vector2i(1, 0), Vector2i(0, 1)],
	[Vector2i(-1, 0), Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1)], [Vector2i(-1, 0), Vector2i(0, 0), Vector2i(1, 0), Vector2i(-1, 1)], [Vector2i(-1, 0), Vector2i(0, 0), Vector2i(0, 1), Vector2i(1, 1)], [Vector2i(1, 0), Vector2i(0, 0), Vector2i(0, 1), Vector2i(-1, 1)]]
const COLORS := ["sky", "yellow", "purple", "orange", "blue", "red", "green"]
var grid := []
var shape := []
var kind := 0
var next_kind := 0
var at := Vector2i.ZERO
var fall := 0.0
var bag := []

func setup(_index: int):
	hearts = false
	grid.clear()
	for i in COLS * ROWS:
		grid.append(-1)
	bag.clear()
	game.need = need
	next_kind = draw_one()
	fresh()

func draw_one() -> int:
	if bag.is_empty():
		bag = range(7)
		for i in range(6, 0, -1):
			var k := dice.randi_range(0, i)
			var kept: int = bag[i]
			bag[i] = bag[k]
			bag[k] = kept
	return bag.pop_back()

func fresh():
	kind = next_kind
	next_kind = draw_one()
	shape = SHAPES[kind].duplicate()
	at = Vector2i(4, 0)
	fall = .6
	if not fits(shape, at):
		game.lose("full well")

func hint() -> String:
	return "Left / Right   ·   Up turns   ·   Down faster   ·   Space drops"

func fits(form: Array, to: Vector2i) -> bool:
	for c in form:
		var p: Vector2i = c + to
		if p.x < 0 or p.x >= COLS or p.y >= ROWS or p.y >= 0 and grid[p.y * COLS + p.x] >= 0:
			return false
	return true

func turned(form: Array) -> Array:
	return form if kind == 1 else form.map(func(c): return Vector2i(-c.y, c.x))

func tick(delta: float):
	if game.hit_key([KEY_LEFT, KEY_A]) and fits(shape, at + Vector2i.LEFT):
		at.x -= 1
		game.sound.play("tick")
	if game.hit_key([KEY_RIGHT, KEY_D]) and fits(shape, at + Vector2i.RIGHT):
		at.x += 1
		game.sound.play("tick")
	if game.hit_key([KEY_UP, KEY_W]):
		for shift in [0, -1, 1, -2, 2]:
			if fits(turned(shape), at + Vector2i(shift, 0)):
				shape = turned(shape)
				at.x += shift
				game.tell("turn")
				break
	fall -= delta * game.pace * (12 if game.down([KEY_DOWN, KEY_S]) else 1)
	if game.hit_key([KEY_SPACE]):
		while fits(shape, at + Vector2i.DOWN):
			at.y += 1
		fall = 0
	if fall > 0:
		return
	fall = maxf(.12, .6 - .03 * game.got)
	if fits(shape, at + Vector2i.DOWN):
		at.y += 1
		return
	for c in shape:
		var p: Vector2i = c + at
		if p.y < 0:
			game.lose("full well")
			return
		grid[p.y * COLS + p.x] = kind
	game.sound.play("bump")
	game.tell("land")
	var full := range(ROWS).filter(func(y): return range(COLS).all(func(x): return grid[y * COLS + x] >= 0))
	for y in full:
		for i in range(y * COLS + COLS - 1, COLS - 1, -1):
			grid[i] = grid[i - COLS]
		for x in COLS:
			grid[x] = -1
		game.take("row", 1, spot(Vector2i(5, y)))
	if full.size() > 1:
		game.add(full.size() * 2, spot(Vector2i(5, full[0])))
		game.tell("combo")
	if game.got >= game.need:
		game.done()
		return
	fresh()

func spot(c: Vector2i) -> Vector2:
	return Vector2(480 - COLS * TILE / 2, 76) + (Vector2(c) + Vector2(.5, .5)) * TILE

func block(at_: Vector2, color: String, ghost := false):
	var r := Rect2(at_ - Vector2.ONE * TILE / 2, Vector2.ONE * TILE)
	Art.plate(self, r, Color(Art.paint(color), .22 if ghost else 1.0), 6, 0 if ghost else 2)
	if not ghost:
		draw_rect(Rect2(r.position + Vector2(6, 5), Vector2(TILE - 12, 4)), Color(1, 1, 1, .45))

func _draw():
	if not game or grid.is_empty():
		return
	Art.plate(self, Rect2(spot(Vector2i.ZERO) - Vector2.ONE * (TILE / 2 + 8), Vector2(COLS, ROWS) * TILE + Vector2(16, 16)), Color(Art.INK, .92), 12, 3, Color("55659c"))
	for i in grid.size():
		var c := Vector2i(i % COLS, floori(i / float(COLS)))
		if grid[i] >= 0:
			block(spot(c), COLORS[grid[i]])
		elif (c.x + c.y) % 2:
			draw_rect(Rect2(spot(c) - Vector2.ONE * TILE / 2, Vector2.ONE * TILE), Color(1, 1, 1, .03))
	var low := at
	while fits(shape, low + Vector2i.DOWN):
		low.y += 1
	for c in shape:
		block(spot(c + low), COLORS[kind], true)
	for c in shape:
		if c.y + at.y >= 0:
			block(spot(c + at), COLORS[kind])
	Art.plate(self, Rect2(660, 96, 150, 118), Color(Art.INK, .9), 14, 0)
	Art.words(self, "Next", Vector2(660, 124), 18, Art.PAPER, 150)
	for c in SHAPES[next_kind]:
		block(Vector2(722, 160) + Vector2(c) * TILE, COLORS[next_kind])
	Art.figure(self, game.hero.get("look", "star"), game.hero.get("tint", "teal"), Vector2(210, 330), 62, game.clock)
