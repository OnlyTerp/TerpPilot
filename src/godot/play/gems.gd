extends "board.gd"
# Swap two neighbours. Three or more in a row burst, the rest falls down.
@export var looks: PackedStringArray = ["gem", "star", "apple", "leaf", "candy"]
@export var tints: PackedStringArray = ["sky", "gold", "red", "green", "pink"]
@export var need := 30
@export var turns := 25
const COLS := 9
const ROWS := 7
const TILE := 60.0
var cells := []
var drop := []
var first := Vector2i(-1, -1)
var chosen := Vector2i(4, 3)
var left := 0
var busy := 0.0
var chain := 0
var bombs := []              # the middle of every run of four or more

func setup(index: int):
	hearts = false
	cells.clear()
	drop.clear()
	for i in COLS * ROWS:
		cells.append(-1)
		drop.append(0.0)
	for i in cells.size():
		while true:
			cells[i] = dice.randi_range(0, looks.size() - 1)
			if runs().is_empty():
				break
	game.need = need + 10 * index
	left = turns
	first = Vector2i(-1, -1)
	busy = 0

func hint() -> String:
	return "Click two neighbours to swap them   ·   S shuffle"

func mix():
	# The same pieces, in new places
	for _try in 60:
		for i in range(cells.size() - 1, 0, -1):
			var k := dice.randi_range(0, i)
			var kept: int = cells[i]
			cells[i] = cells[k]
			cells[k] = kept
		if runs().is_empty() and move_there():
			break
	first = Vector2i(-1, -1)
	for i in drop.size():
		drop[i] = 40.0 + 6 * (i % COLS)
	game.sound.play("open")
	game.toast("Shuffled!")
	game.tell("shuffle")

func counters() -> Array:
	return ["Moves left %d" % left]

func at(c: Vector2i) -> Vector2:
	return Vector2(480 - COLS * TILE / 2 + TILE / 2, 74 + TILE / 2) + Vector2(c) * TILE

func of(x: int, y: int) -> int:
	return cells[y * COLS + x]

func runs() -> Dictionary:
	var out := {}
	bombs.clear()
	for y in ROWS:
		for x in COLS:
			var k := of(x, y)
			if k < 0:
				continue
			for way in [Vector2i(1, 0), Vector2i(0, 1)]:
				var n := 1
				while x + way.x * n < COLS and y + way.y * n < ROWS and of(x + way.x * n, y + way.y * n) == k:
					n += 1
				if n >= 3:
					if n >= 4:
						bombs.append(Vector2i(x, y) + way * (n >> 1))
					for i in n:
						out[Vector2i(x, y) + way * i] = true
	return out

func swap(a: Vector2i, b: Vector2i):
	var kept: int = cells[a.y * COLS + a.x]
	cells[a.y * COLS + a.x] = cells[b.y * COLS + b.x]
	cells[b.y * COLS + b.x] = kept

func good(a: Vector2i, b: Vector2i) -> bool:
	if b.x >= COLS or b.y >= ROWS:
		return false
	swap(a, b)
	var yes := not runs().is_empty()
	swap(a, b)
	return yes

func move_there() -> Array:
	for y in ROWS:
		for x in COLS:
			for way in [Vector2i(1, 0), Vector2i(0, 1)]:
				if good(Vector2i(x, y), Vector2i(x, y) + way):
					return [Vector2i(x, y), Vector2i(x, y) + way]
	return []

func help():
	var pair := move_there()
	if pair:
		first = pair[0]
		game.fx.burst(at(pair[0]), Art.GOLD, 8)
		game.fx.burst(at(pair[1]), Art.GOLD, 8)

func tick(delta: float):
	for i in drop.size():
		drop[i] = move_toward(drop[i], 0, 520 * delta)
	busy = maxf(0, busy - delta)
	if busy > 0:
		return
	var hit := runs()
	if hit:
		chain += 1
		for c in bombs:
			# Four alike set off a bomb: the whole row goes
			for x in COLS:
				hit[Vector2i(x, c.y)] = true
			game.sound.play("beat", .6)
			game.shake(6)
			game.burst(at(c), "orange", 40)
			game.tell("bomb")
		for c in hit:
			game.fx.burst(at(c), Art.paint(tints[of(c.x, c.y)]), 4)
			cells[c.y * COLS + c.x] = -1
		game.got += hit.size()
		game.score += hit.size() * chain
		game.sound.play("take", 1 + .12 * chain)
		game.tell("match")
		if chain > 1:
			game.fx.float_up("x%d" % chain, at(hit.keys()[0]))
			game.tell("chain", str(chain))
		for x in COLS:
			var to := ROWS - 1
			for y in range(ROWS - 1, -1, -1):
				if of(x, y) >= 0:
					var k := of(x, y)
					cells[y * COLS + x] = -1
					cells[to * COLS + x] = k
					drop[to * COLS + x] = (to - y) * TILE
					to -= 1
			for y in range(to, -1, -1):
				cells[y * COLS + x] = dice.randi_range(0, looks.size() - 1)
				drop[y * COLS + x] = (to + 1) * TILE + 40
		busy = .34
		return
	chain = 0
	if game.got >= game.need:
		game.done()
		return
	if left <= 0:
		game.lose("last move")
		return
	if move_there().is_empty():
		game.toast("New pieces!")
		setup(game.level)
		return
	if game.hit_key([KEY_S]):
		mix()
		return
	if not game.clicked:
		return
	var c := Vector2i(((game.mouse - at(Vector2i.ZERO)) / TILE + Vector2(.5, .5)).floor())
	if not Rect2i(0, 0, COLS, ROWS).has_point(c):
		return
	if (c - first).length_squared() == 1:
		var a := first
		first = Vector2i(-1, -1)
		if good(a if a < c else c, c if a < c else a):
			swap(a, c)
			left -= 1
			busy = .1
			game.tell("swap")
		else:
			game.sound.play("bump")
	else:
		first = c
		game.sound.play("tick")

func _draw():
	if not game or cells.is_empty():
		return
	Art.plate(self, Rect2(at(Vector2i.ZERO) - Vector2.ONE * (TILE / 2 + 8), Vector2(COLS, ROWS) * TILE + Vector2(16, 16)), Color(Art.INK, .88), 14, 0)
	for y in ROWS:
		for x in COLS:
			var c := Vector2i(x, y)
			if (x + y) % 2:
				draw_rect(Rect2(at(c) - Vector2.ONE * TILE / 2, Vector2.ONE * TILE), Color(1, 1, 1, .05))
			if c == first:
				Art.plate(self, Rect2(at(c) - Vector2.ONE * TILE / 2, Vector2.ONE * TILE), Color(Art.GOLD, .5), 10, 3, Art.GOLD)
			var k := of(x, y)
			if k >= 0:
				Art.figure(self, looks[k], tints[k], at(c) - Vector2(0, drop[y * COLS + x]), 21, game.clock if c == first else 0.0)
