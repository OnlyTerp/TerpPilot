extends "board.gd"
# Three quiet puzzles on a square board: slide the numbers into order, put out every light, or join equal tiles.
## slide, lights, join
@export var style := "slide"
@export var size := 3
@export var goal_tile := 64
@export var look := ""
var cells := []
var moves := 0
var back_way := []
var chosen := Vector2i.ZERO
var shuffles := 0
var todo := {}              # for the hint: what is still to press
var pop := {}
const SHADES := {2: "sky", 4: "teal", 8: "green", 16: "yellow", 32: "orange", 64: "red", 128: "pink", 256: "purple", 512: "blue", 1024: "gold", 2048: "gold"}

func setup(index: int):
	hearts = false
	dice.seed = 11 + index * 7 + shuffles * 101
	todo.clear()
	moves = 0
	back_way.clear()
	pop.clear()
	cells.clear()
	var n := size if style != "join" else 4
	match style:
		"slide":
			for i in n * n:
				cells.append((i + 1) % (n * n))
			var free := Vector2i(n - 1, n - 1)
			var last := Vector2i.ZERO
			for i in 24 + 16 * index:
				var ways := [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT].filter(func(w): return Rect2i(0, 0, n, n).has_point(free + w) and w != -last)
				var way: Vector2i = ways[dice.randi_range(0, ways.size() - 1)]
				back_way.push_front(free)
				put(free, of(free + way))
				free += way
				put(free, 0)
				last = way
		"lights":
			for i in n * n:
				cells.append(0)
			while back_way.size() < 4 + index:
				var c := Vector2i(dice.randi_range(0, n - 1), dice.randi_range(0, n - 1))
				if not back_way.has(c):
					back_way.append(c)
					todo[c] = true
					flip(c)
		"join":
			for i in 16:
				cells.append(0)
			grow()
			grow()
	game.need = 0

func help():
	if style == "lights" and todo.size():
		chosen = todo.keys()[0]
		game.toast("Press the marked lamp")
	elif style == "slide" and moves < back_way.size() and todo.is_empty():
		game.toast("Slide the %d" % of(back_way[moves]))
	else:
		game.toast("Shuffle, and ask at the beginning" if style == "slide" else "Keep the big ones in one corner")

func side() -> int:
	return 4 if style == "join" else size

func of(c: Vector2i) -> int:
	return cells[c.y * side() + c.x]

func put(c: Vector2i, what: int):
	cells[c.y * side() + c.x] = what

func flip(c: Vector2i):
	for w in [Vector2i.ZERO, Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
		if Rect2i(0, 0, size, size).has_point(c + w):
			put(c + w, 1 - of(c + w))

func grow():
	var free := range(16).filter(func(i): return cells[i] == 0)
	if free:
		var i: int = free[dice.randi_range(0, free.size() - 1)]
		cells[i] = 4 if dice.randf() < .12 else 2
		pop[i] = game.clock

func hint() -> String:
	return {"slide": "Click a tile next to the gap, or arrows   ·   S shuffles", "lights": "Click a lamp: it and its neighbours change   ·   S shuffles", "join": "Arrows push all tiles; equal ones join"}[style]

func counters() -> Array:
	return ["Moves %d" % moves] + (["Goal %d" % goal_tile] if style == "join" else [])

func tile() -> float:
	return 410.0 / side()

func at(c) -> Vector2:
	return Vector2(480, 286) + (Vector2(c) - Vector2.ONE * (side() - 1) / 2.0) * tile()

func line(way: Vector2i, k: int) -> Array:
	# The four places of a row, beginning where the tiles go
	return range(4).map(func(i): return Vector2i(k if way.y else (i if way.x < 0 else 3 - i), k if way.x else (i if way.y < 0 else 3 - i)))

func pushed(way: Vector2i) -> Array:
	var out := cells.duplicate()
	var joined := 0
	for k in 4:
		var row := line(way, k).map(func(c): return of(c)).filter(func(v): return v)
		var i := 0
		while i + 1 < row.size():
			if row[i] == row[i + 1]:
				row[i] *= 2
				joined += row[i]
				row.remove_at(i + 1)
			i += 1
		var places := line(way, k)
		for j in 4:
			out[places[j].y * 4 + places[j].x] = row[j] if j < row.size() else 0
	return [out, joined]

func tick(_delta: float):
	if style != "join" and game.hit_key([KEY_S]):
		shuffles += 1
		setup(game.level)
		game.sound.play("power")
		game.tell("shuffle")
		return
	var way := Vector2i.ZERO
	for pair in [[[KEY_LEFT, KEY_A], Vector2i.LEFT], [[KEY_RIGHT, KEY_D], Vector2i.RIGHT], [[KEY_UP, KEY_W], Vector2i.UP], [[KEY_DOWN], Vector2i.DOWN]]:
		if game.hit_key(pair[0]):
			way = pair[1]
	var c := Vector2i(((game.mouse - at(Vector2i.ZERO)) / tile() + Vector2(.5, .5)).floor())
	var click: bool = game.clicked and Rect2i(0, 0, side(), side()).has_point(c)
	match style:
		"slide":
			var free := Vector2i(cells.find(0) % size, floori(cells.find(0) / float(size)))
			var from := free - way if way else c
			if (way or click) and Rect2i(0, 0, size, size).has_point(from) and (from - free).length_squared() == 1:
				put(free, of(from))
				if moves < back_way.size() and from != back_way[moves]:
					todo[from] = true           # off the known way: no more hints for this one
				put(from, 0)
				moved()
				if range(size * size).all(func(i): return cells[i] == (i + 1) % (size * size)):
					solved()
		"lights":
			if way:
				chosen = (chosen + way).clamp(Vector2i.ZERO, Vector2i.ONE * (size - 1))
			if click or game.hit_key([KEY_SPACE, KEY_ENTER]):
				chosen = c if click else chosen
				flip(chosen)
				if todo.has(chosen):
					todo.erase(chosen)
				else:
					todo[chosen] = true
				moved()
				if not cells.has(1):
					solved()
		"join":
			if way:
				var next := pushed(way)
				if next[0] != cells:
					cells = next[0]
					game.score += next[1]
					if next[1]:
						game.sound.play("take", 1 + minf(1, next[1] / 128.0))
						game.tell("join")
					moved()
					grow()
					if cells.max() >= goal_tile * (1 << game.level):
						solved()
					elif [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN].all(func(w): return pushed(w)[0] == cells):
						game.lose("full board")

func moved():
	moves += 1
	game.sound.play("tick")
	game.tell("move")

func solved():
	if style != "join":
		game.add(maxi(5, 100 - moves))
	game.tell("solved")
	game.done()

func _draw():
	if not game or cells.is_empty():
		return
	var n := side()
	Art.plate(self, Rect2(at(Vector2i.ZERO) - Vector2.ONE * (tile() / 2 + 10), Vector2.ONE * (tile() * n + 20)), Color(Art.INK, .9), 18, 0)
	for y in n:
		for x in n:
			var c := Vector2i(x, y)
			var v := of(c)
			var r := Rect2(at(c) - Vector2.ONE * (tile() / 2 - 5), Vector2.ONE * (tile() - 10))
			match style:
				"slide":
					if v:
						Art.plate(self, r, Art.paint(["red", "orange", "yellow", "green", "teal", "sky", "purple", "pink", "gold", "white", "grey"][(v - 1) % 11]), 14, 3)
						if look:
							Art.figure(self, look, "white", r.get_center() - Vector2(0, tile() * .12), tile() * .2)
						Art.words(self, str(v), Vector2(r.position.x, r.get_center().y + (tile() * .36 if look else 17.0)), 30 if look else 48, Art.INK, r.size.x)
				"lights":
					Art.plate(self, r, Color("3a4268") if not v else Art.TINT.gold, 14, 4, Art.PAPER if c == chosen else Art.INK)
					Art.figure(self, look if look else "lantern", "gold" if v else "black", r.get_center(), tile() * .28, game.clock)
				"join":
					var late: float = clampf((game.clock - pop.get(y * 4 + x, -1.0)) * 7, .3, 1)
					if v:
						r = Rect2(r.get_center() - r.size * late / 2, r.size * late)
					Art.plate(self, r, Art.paint(SHADES.get(v, "gold")) if v else Color("2b3152"), 12, 3 if v else 0)
					if v:
						Art.words(self, str(v), Vector2(r.position.x, r.get_center().y + 14), 40 if v < 100 else 32, Art.INK, r.size.x)
