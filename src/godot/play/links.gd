extends "board.gd"
# Draw a line between the two dots of each colour. Lines may not cross.
## Each level: rows with letters for the dots, a point for free
@export var maps: PackedStringArray
## A way that works, for the hint: the same rows, every cell of a line with its letter
@export var answers: PackedStringArray
@export var looks: PackedStringArray
const TINTS := ["red", "sky", "gold", "green", "purple", "orange", "pink", "teal"]
var dots := {}
var lines := {}
var size := Vector2i.ZERO
var tile := 60.0
var drawing := ""
var chosen := Vector2i.ZERO
var moves := 0
var past := []
var shown := {}

func setup(index: int):
	hearts = false
	dots.clear()
	lines.clear()
	past.clear()
	shown.clear()
	drawing = ""
	moves = 0
	var rows := maps[index % maps.size()].split("|")
	size = Vector2i(rows[0].length(), rows.size())
	tile = minf(66, 420.0 / size.y)
	for y in size.y:
		for x in size.x:
			if rows[y][x] != ".":
				dots[Vector2i(x, y)] = rows[y][x]
	chosen = dots.keys()[0]
	game.need = dots.size() >> 1

func at(c) -> Vector2:
	return Vector2(480, 286) + (Vector2(c) - Vector2(size - Vector2i.ONE) / 2.0) * tile

func hint() -> String:
	return "Drag from dot to dot   ·   Z undo   ·   R again"

func left_over() -> int:
	return dots.size() + 3 - moves

func counters() -> Array:
	return ["Moves left %d" % maxi(0, left_over())] if game.options.get("limit") else ["Moves %d" % moves]

func owner_of(c: Vector2i) -> String:
	for letter in lines:
		if lines[letter].has(c):
			return letter
	return ""

func whole(letter: String) -> bool:
	return lines.has(letter) and lines[letter].size() > 1 and dots.get(lines[letter][-1], "") == letter

func start(c: Vector2i):
	var letter: String = dots.get(c, "")
	if not letter and owner_of(c):
		letter = owner_of(c)
		if lines[letter][-1] != c:
			return
	elif letter:
		past.append(lines.duplicate(true))
		lines[letter] = [c]
		moves += 1
		game.sound.play("tick")
	drawing = letter
	count()

func reach(c: Vector2i):
	if not drawing or not lines.has(drawing):
		return
	var line: Array = lines[drawing]
	var last: Vector2i = line[-1]
	if c == last or (c - last).length_squared() != 1 or not Rect2i(Vector2i.ZERO, size).has_point(c):
		return
	if line.size() > 1 and line[-2] == c:
		line.pop_back()             # back the same way
		return
	if whole(drawing) or line.has(c) or dots.has(c) and dots[c] != drawing or owner_of(c):
		return
	line.append(c)
	if whole(drawing):
		game.sound.play("take")
		game.burst(at(c), TINTS[drawing.unicode_at(0) % 8], 14)
		game.tell("place", "pair")
		drawing = ""
	count()

func count():
	game.got = dots.values().filter(func(l): return whole(l)).size() >> 1
	if game.got >= game.need:
		game.add(maxi(5, 40 - moves))
		game.tell("solved")
		game.done()

func help():
	var rows := answers[game.level % answers.size()].split("|")
	for c in dots:
		if not whole(dots[c]):
			shown.clear()
			for y in size.y:
				for x in size.x:
					if rows[y][x] == dots[c]:
						shown[Vector2i(x, y)] = game.clock + 3
			return

func tick(_delta: float):
	var c := Vector2i(((game.mouse - at(Vector2i.ZERO)) / tile + Vector2(.5, .5)).floor())
	if game.clicked:
		start(c)
	elif game.held.get("click", false) and drawing:
		var last: Vector2i = lines[drawing][-1]
		if c != last:
			var way := (c - last).sign()
			reach(last + (Vector2i(way.x, 0) if absi(c.x - last.x) >= absi(c.y - last.y) else Vector2i(0, way.y)))
	for pair in [[KEY_LEFT, Vector2i.LEFT], [KEY_RIGHT, Vector2i.RIGHT], [KEY_UP, Vector2i.UP], [KEY_DOWN, Vector2i.DOWN]]:
		if game.hit_key([pair[0]]):
			chosen = (chosen + pair[1]).clamp(Vector2i.ZERO, size - Vector2i.ONE)
			reach(chosen)
	if game.hit_key([KEY_SPACE, KEY_ENTER]):
		if drawing:
			drawing = ""
		else:
			start(chosen)
	if game.hit_key([KEY_Z]) and past.size():
		lines = past.pop_back()
		drawing = ""
		game.tell("undo")
		count()

func _draw():
	if not game or dots.is_empty():
		return
	Art.plate(self, Rect2(at(Vector2i.ZERO) - Vector2.ONE * (tile / 2 + 10), Vector2(size) * tile + Vector2(20, 20)), Color(Art.INK, .92), 16, 0)
	for y in size.y:
		for x in size.x:
			Art.plate(self, Rect2(at(Vector2i(x, y)) - Vector2.ONE * (tile / 2 - 2), Vector2.ONE * (tile - 4)), Color("34406e") if Vector2i(x, y) != chosen else Color("46558c"), 8, 0)
			if shown.get(Vector2i(x, y), 0.0) > game.clock:
				draw_circle(at(Vector2i(x, y)), 8, Color(1, 1, 1, .6))
	for letter in lines:
		var color := Art.paint(TINTS[letter.unicode_at(0) % 8])
		var line: Array = lines[letter]
		for wide in [tile * .42, tile * .3]:
			for i in line.size():
				draw_circle(at(line[i]), wide / 2, Art.INK if wide > tile * .4 else color)
				if i:
					draw_line(at(line[i - 1]), at(line[i]), Art.INK if wide > tile * .4 else color, wide)
	for c in dots:
		var number: int = dots[c].unicode_at(0)
		draw_circle(at(c), tile * .38, Art.INK)
		draw_circle(at(c), tile * .33, Art.paint(TINTS[number % 8]))
		if looks.size():
			Art.figure(self, looks[number % looks.size()], "white", at(c), tile * .2)
	Art.figure(self, game.hero.get("look", "star"), game.hero.get("tint", "teal"), Vector2(110, 420), 44, game.clock)
